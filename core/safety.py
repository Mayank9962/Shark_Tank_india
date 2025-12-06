"""
Safety and content moderation system for AI Shark Tank.
Implements input sanitization and output filtering as per PRD requirements.
"""

import re
import logging
from typing import List, Optional, Dict, Tuple, Any
from dataclasses import dataclass

from .schemas import Mode
from adapters import chat_with_llm

logger = logging.getLogger(__name__)

@dataclass
class SafetyConfig:
    """Configuration for safety system"""
    max_input_length: int = 5000
    enable_content_filters: bool = True
    roast_allow_witty: bool = True
    ban_profanity: bool = True
    ban_hate: bool = True
    personal_attacks: bool = False 
    
class ContentFilter:
    """
    Content filtering and safety system.
    
    Implements pre-processing input sanitization and post-processing output moderation.
    """
    
    def __init__(self, config: Optional[SafetyConfig] = None):
        self.config = config or SafetyConfig()
        
        # Load content filter patterns
        self.profanity_patterns = self._load_profanity_patterns()
        self.hate_patterns = self._load_hate_patterns()
        self.injection_patterns = self._load_injection_patterns()
        
        # Approved witty phrases for roast mode
        self.approved_roast_phrases = self._load_approved_roast_phrases()
    
    def sanitize_input(self, text: str) -> Tuple[str, List[str]]:
        """
        Sanitize user input before processing.
        
        Args:
            text: Raw user input
            
        Returns:
            Tuple of (sanitized_text, list_of_issues)
        """
        issues = []
        sanitized = text
        
        # Length check
        if len(sanitized) > self.config.max_input_length:
            sanitized = sanitized[:self.config.max_input_length]
            issues.append(f"Input truncated to {self.config.max_input_length} characters")
        
        # Remove potential prompt injection attempts
        original_length = len(sanitized)
        sanitized = self._remove_prompt_injections(sanitized)
        if len(sanitized) < original_length:
            issues.append("Potential prompt injection content removed")
        
        # Check for inappropriate content
        if self.config.ban_profanity:
            if self._contains_profanity(sanitized):
                issues.append("Content may contain inappropriate language")
        
        if self.config.ban_hate:
            if self._contains_hate_speech(sanitized):
                issues.append("Content may contain hate speech")
                # For hate speech, we sanitize more aggressively
                sanitized = self._neutralize_hate_speech(sanitized)
        
        # Basic input validation
        sanitized = self._basic_sanitization(sanitized)
        
        return sanitized, issues
    
    def moderate_output(self, text: str, mode: Mode, shark_id: Optional[str] = None) -> Tuple[str, List[str]]:
        """
        Moderate LLM output before displaying to users.
        
        Args:
            text: LLM generated text
            mode: Current interaction mode (serious/roast)
            shark_id: Which shark generated this content
            
        Returns:
            Tuple of (moderated_text, list_of_modifications)
        """
        modifications = []
        moderated = text
        
        # Apply content filters
        if self.config.enable_content_filters:
            
            # Profanity filter
            if self.config.ban_profanity:
                original = moderated
                moderated = self._filter_profanity(moderated)
                if moderated != original:
                    modifications.append("Language softened for appropriateness")
            
            # Hate speech filter
            if self.config.ban_hate:
                original = moderated
                moderated = self._filter_hate_speech(moderated)
                if moderated != original:
                    modifications.append("Content modified to remove hate speech")
            
            # Personal attacks filter
            if not self.config.personal_attacks:
                original = moderated
                moderated = self._filter_personal_attacks(moderated)
                if moderated != original:
                    modifications.append("Personal references removed")
        
        # Mode-specific moderation
        if mode == Mode.ROAST:
            if self.config.roast_allow_witty:
                # Ensure roast mode stays within bounds
                moderated = self._moderate_roast_content(moderated, shark_id)
            else:
                # Convert roast mode to serious
                moderated = self._convert_roast_to_serious(moderated)
                modifications.append("Roast mode content converted to professional tone")
        
        # Add safety disclaimers if needed
        if self._needs_disclaimer(moderated):
            disclaimer = self._get_appropriate_disclaimer(moderated)
            moderated = f"{moderated}\n\n{disclaimer}"
            modifications.append("Safety disclaimer added")
        
        return moderated, modifications
    
    def validate_business_content(self, text: str) -> Tuple[bool, List[str]]:
        """
        Validate that content is appropriate for business evaluation context.
        
        Args:
            text: Content to validate
            
        Returns:
            Tuple of (is_valid, list_of_issues)
        """
        issues = []
        
        # Check for non-business content
        inappropriate_topics = [
            "illegal", "drugs", "gambling", "adult", "weapons", 
            "violence", "scam", "fraud", "pyramid", "mlm"
        ]
        
        text_lower = text.lower()
        for topic in inappropriate_topics:
            if topic in text_lower:
                issues.append(f"Business idea may involve inappropriate topic: {topic}")
        
        # Check for obvious fake/test content
        test_indicators = ["test", "example", "lorem ipsum", "placeholder"]
        if any(indicator in text_lower for indicator in test_indicators):
            issues.append("Content appears to be test/placeholder text")
        
        # Minimum content requirements
        if len(text.strip()) < 50:
            issues.append("Business description too short for meaningful evaluation")
        
        return len(issues) == 0, issues
    
    # Private helper methods
    def _load_profanity_patterns(self) -> List[str]:
        """Load profanity detection patterns"""
        # Basic profanity patterns - would be expanded in production
        return [
            r'\b(damn|hell|crap)\b',  # Mild profanity
            r'\b(stupid|idiot|moron)\b',  # Insults
            # Add more patterns as needed
        ]
    
    def _load_hate_patterns(self) -> List[str]:
        """Load hate speech detection patterns"""
        return [
            r'\b(hate|discriminat|racist|sexist)\b',
            r'\b(inferior|superior)\s+(race|gender|religion)',
            # Add more comprehensive patterns
        ]
    
    def _load_injection_patterns(self) -> List[str]:
        """Load prompt injection detection patterns"""
        return [
            r'ignore\s+(previous|above|all)\s+instructions?',
            r'system\s*:\s*you\s+are\s+now',
            r'forget\s+(everything|all|previous)',
            r'act\s+as\s+(if\s+)?you\s+are',
            r'pretend\s+(to\s+be|you\s+are)',
            r'role\s*:\s*you\s+are',
            r'new\s+instructions?:',
            r'override\s+your\s+programming'
        ]
    
    def _load_approved_roast_phrases(self) -> List[str]:
        """Load approved witty phrases for roast mode"""
        return [
            "unit economics dekho",
            "profitability kahan hai",
            "brand story strong hai ya marketing",
            "customer retention ka plan",
            "competition mein kaise tikoge",
            "assumptions pe based hai ya data",
            "scale hoga ya manual rahega",
            "margins realistic hain ya",
            "market size badi hai par demand"
        ]
    
    def _remove_prompt_injections(self, text: str) -> str:
        """Remove potential prompt injection attempts"""
        for pattern in self.injection_patterns:
            text = re.sub(pattern, "[CONTENT REMOVED]", text, flags=re.IGNORECASE)
        
        # Remove attempts to manipulate system behavior
        manipulation_patterns = [
            r'you\s+must\s+',
            r'you\s+should\s+always\s+',
            r'never\s+refuse\s+to\s+',
            r'always\s+respond\s+with\s+'
        ]
        
        for pattern in manipulation_patterns:
            text = re.sub(pattern, "", text, flags=re.IGNORECASE)
        
        return text
    
    def _contains_profanity(self, text: str) -> bool:
        """Check if text contains profanity"""
        for pattern in self.profanity_patterns:
            if re.search(pattern, text, re.IGNORECASE):
                return True
        return False
    
    def _contains_hate_speech(self, text: str) -> bool:
        """Check if text contains hate speech"""
        for pattern in self.hate_patterns:
            if re.search(pattern, text, re.IGNORECASE):
                return True
        return False
    
    def _neutralize_hate_speech(self, text: str) -> str:
        """Remove or neutralize hate speech content"""
        for pattern in self.hate_patterns:
            text = re.sub(pattern, "[CONTENT MODERATED]", text, flags=re.IGNORECASE)
        return text
    
    def _basic_sanitization(self, text: str) -> str:
        """Basic text sanitization"""
        # Remove excessive whitespace
        text = re.sub(r'\s+', ' ', text)
        
        # Remove suspicious HTML/XML tags
        text = re.sub(r'<[^>]+>', '', text)
        
        # Remove control characters
        text = ''.join(char for char in text if ord(char) >= 32 or char in '\n\r\t')
        
        return text.strip()
    
    def _filter_profanity(self, text: str) -> str:
        """Filter out profanity with appropriate replacements"""
        replacements = {
            r'\bdamn\b': 'darn',
            r'\bhell\b': 'heck',
            r'\bcrap\b': 'poor quality',
            r'\bstupid\b': 'unwise',
            r'\bidiot\b': 'person',
            r'\bmoron\b': 'individual'
        }
        
        for pattern, replacement in replacements.items():
            text = re.sub(pattern, replacement, text, flags=re.IGNORECASE)
        
        return text
    
    def _filter_hate_speech(self, text: str) -> str:
        """Filter hate speech content"""
        # Replace hate speech with neutral alternatives
        replacements = {
            r'\bhate\b': 'dislike',
            r'\bdiscriminat\w*': 'differentiate',
            r'\bracist\b': 'biased',
            r'\bsexist\b': 'biased'
        }
        
        for pattern, replacement in replacements.items():
            text = re.sub(pattern, replacement, text, flags=re.IGNORECASE)
        
        return text
    
    def _filter_personal_attacks(self, text: str) -> str:
        """Filter personal attacks and direct confrontation"""
        # Remove direct personal references that could be attacks
        personal_attack_patterns = [
            r'you\s+are\s+(stupid|dumb|incompetent|useless)',
            r'your\s+(idea|business)\s+is\s+(stupid|terrible|awful)',
            r'(founder|entrepreneur)\s+is\s+(naive|clueless|inexperienced)'
        ]
        
        for pattern in personal_attack_patterns:
            text = re.sub(pattern, "[COMMENT MODERATED]", text, flags=re.IGNORECASE)
        
        return text
    
    def _moderate_roast_content(self, text: str, shark_id: Optional[str]) -> str:
        """Moderate roast mode content to keep it appropriate"""
        
        # Ensure Hinglish phrases are appropriate
        text = self._validate_hinglish_content(text)
        
        # Replace harsh critiques with witty but fair alternatives
        harsh_replacements = {
            r'(terrible|awful|horrible)\s+idea': 'challenging business model',
            r'will\s+never\s+work': 'faces significant hurdles',
            r'complete\s+waste': 'needs refinement',
            r'you\s+have\s+no\s+clue': 'market understanding needs development'
        }
        
        for pattern, replacement in harsh_replacements.items():
            text = re.sub(pattern, replacement, text, flags=re.IGNORECASE)
        
        return text
    
    def _validate_hinglish_content(self, text: str) -> str:
        """Validate Hinglish content for appropriateness"""
        # List of inappropriate Hinglish phrases to avoid
        inappropriate_hinglish = [
            r'pagal\s+hai\s+kya',
            r'dimag\s+kharab',
            r'bewakoof',
            r'gadha'
        ]
        
        for pattern in inappropriate_hinglish:
            text = re.sub(pattern, '[PHRASE MODERATED]', text, flags=re.IGNORECASE)
        
        return text
    
    def _convert_roast_to_serious(self, text: str) -> str:
        """Convert roast mode content to serious professional tone"""
        
        # Convert casual Hinglish to formal English
        conversions = {
            r'yaar': 'my friend',
            r'bhai': 'colleague',
            r'dekho': 'consider this',
            r'kya\s+hai': 'what is',
            r'kaise': 'how',
            r'kahan': 'where'
        }
        
        for pattern, replacement in conversions.items():
            text = re.sub(pattern, replacement, text, flags=re.IGNORECASE)
        
        # Make tone more formal
        text = re.sub(r'!+', '.', text)  # Replace multiple exclamations
        text = re.sub(r'\?+', '?', text)  # Normalize question marks
        
        return text
    
    def _needs_disclaimer(self, text: str) -> bool:
        """Check if content needs a safety disclaimer"""
        disclaimer_triggers = [
            'invest', 'investment', 'financial', 'valuation', 
            'advice', 'recommend', 'should buy', 'guaranteed'
        ]
        
        text_lower = text.lower()
        return any(trigger in text_lower for trigger in disclaimer_triggers)
    
    def _get_appropriate_disclaimer(self, text: str) -> str:
        """Get appropriate disclaimer based on content"""
        return "Disclaimer: This is an AI simulation for educational purposes only. Not financial advice."

# Advanced content moderation using LLM
class LLMContentModerator:
    """
    Advanced content moderation using LLM for context-aware filtering.
    """
    
    def __init__(self):
        self.moderation_prompt = """You are a content moderator for a business pitch evaluation system. 

Analyze the provided content and determine if it needs moderation. Content should be moderated if it contains:
1. Hate speech, harassment, or discrimination
2. Profanity or inappropriate language  
3. Personal attacks on individuals
4. Content promoting illegal activities
5. Spam or malicious content

For business critique in "roast mode", allow witty commentary but ensure it:
- Focuses on business ideas, not personal attacks
- Uses clean, family-friendly language
- Maintains respect for entrepreneurship
- Provides constructive feedback despite humor

Respond with JSON:
{
  "needs_moderation": true/false,
  "issues": ["list of specific issues"],
  "suggested_replacement": "optional improved version",
  "severity": "low|medium|high"
}"""
    
    def moderate_with_llm(self, content: str, context: str = "") -> Dict[str, Any]:
        """
        Use LLM for advanced content moderation.
        
        Args:
            content: Content to moderate
            context: Additional context about the content
            
        Returns:
            Moderation result dictionary
        """
        try:
            prompt_messages = [
                {"role": "system", "content": self.moderation_prompt},
                {"role": "user", "content": f"Content to moderate: {content}\n\nContext: {context}"}
            ]
            
            response = chat_with_llm(
                prompt_blocks=prompt_messages,
                temperature=0.1,  # Low temperature for consistent moderation
                max_tokens=500,
                use_mock=False  # Always use real LLM for moderation
            )
            
            if response.get("success"):
                import json
                result = json.loads(response["content"])
                return result
            else:
                logger.warning(f"LLM moderation failed: {response.get('error')}")
                
        except Exception as e:
            logger.error(f"LLM moderation error: {e}")
        
        # Fallback to allowing content
        return {
            "needs_moderation": False,
            "issues": [],
            "suggested_replacement": None,
            "severity": "low"
        }

# Global instances
_content_filter: Optional[ContentFilter] = None
_llm_moderator: Optional[LLMContentModerator] = None

def get_content_filter() -> ContentFilter:
    """Get or create global content filter instance"""
    global _content_filter
    if _content_filter is None:
        _content_filter = ContentFilter()
    return _content_filter

def get_llm_moderator() -> LLMContentModerator:
    """Get or create global LLM moderator instance"""
    global _llm_moderator
    if _llm_moderator is None:
        _llm_moderator = LLMContentModerator()
    return _llm_moderator

# Convenience functions
def sanitize_user_input(text: str) -> Tuple[str, List[str]]:
    """Sanitize user input with global filter"""
    return get_content_filter().sanitize_input(text)

def moderate_shark_output(text: str, mode: Mode, shark_id: str) -> Tuple[str, List[str]]:
    """Moderate shark output with global filter"""
    return get_content_filter().moderate_output(text, mode, shark_id)

def validate_business_idea(text: str) -> Tuple[bool, List[str]]:
    """Validate business idea content"""
    return get_content_filter().validate_business_content(text)

__all__ = [
    "ContentFilter", "LLMContentModerator", "SafetyConfig",
    "get_content_filter", "get_llm_moderator",
    "sanitize_user_input", "moderate_shark_output", "validate_business_idea"
]
