"""
Prompt templates and builders for AI Shark Tank system.
Handles all LLM prompt construction with safety and consistency.
"""

import json
import yaml
from typing import Dict, List, Optional, Any
from pathlib import Path

from .schemas import (
    PitchBrief, SharkId, Mode, RoundType, 
    serialize_for_llm, SharkTake, CrossTalkSummary
)

class PromptBuilder:
    """
    Central prompt builder for all LLM interactions.
    Ensures consistent format and safety across all prompts.
    """
    
    def __init__(self, personas_path: str = "agents/", config_path: str = "config/personas.yaml"):
        self.personas_path = Path(personas_path)
        self.config_path = Path(config_path)
        self.personas = self._load_personas()
        self.common_prompts = self._load_common_prompts()
    
    def _load_personas(self) -> Dict[str, Dict[str, Any]]:
        """Load all shark persona data"""
        personas = {}
        
        for shark_id in SharkId:
            persona_file = self.personas_path / f"{shark_id.value}.json"
            try:
                with open(persona_file, 'r', encoding='utf-8') as f:
                    personas[shark_id.value] = json.load(f)
            except FileNotFoundError:
                print(f"Warning: Persona file not found: {persona_file}")
                personas[shark_id.value] = self._create_fallback_persona(shark_id.value)
        
        return personas
    
    def _load_common_prompts(self) -> Dict[str, str]:
        """Load common prompt templates"""
        try:
            with open(self.config_path, 'r', encoding='utf-8') as f:
                config = yaml.safe_load(f)
                return config.get('common_prompts', {})
        except FileNotFoundError:
            return self._create_fallback_common_prompts()
    
    def _create_fallback_persona(self, shark_id: str) -> Dict[str, Any]:
        """Create fallback persona if file missing"""
        return {
            "id": shark_id,
            "display_name": f"{shark_id.title()} (Fallback)",
            "system_prompt": f"You are {shark_id}, a business investor evaluating pitches.",
            "developer_prompt": "Evaluate the business idea and provide structured feedback.",
            "style_snippets": {"serious_mode": ["Let me evaluate this business idea."]},
            "offer_preferences": {
                "ticket_min_inr": 1000000,
                "ticket_max_inr": 10000000,
                "equity_min_pct": 2.0,
                "equity_max_pct": 15.0
            }
        }
    
    def _create_fallback_common_prompts(self) -> Dict[str, str]:
        """Create fallback common prompts"""
        return {
            "rounds_protocol": "Follow the rounds protocol: Initial → Interrogation → Cross-talk → Offer",
            "valuation_guidelines": "Use realistic valuation methods based on business category",
            "safety_guidelines": "Maintain professional tone and avoid inappropriate content"
        }
    
    def build_system_message(self, shark_id: SharkId) -> str:
        """
        Build system message for a specific shark.
        
        Args:
            shark_id: Which shark persona to use
            
        Returns:
            System prompt string
        """
        persona = self.personas.get(shark_id.value, {})
        
        system_prompt = persona.get('system_prompt', f"You are {shark_id.value}, a business investor.")
        
        # Add safety guidelines
        safety_note = """

IMPORTANT SAFETY GUIDELINES:
- This is an AI simulation for educational purposes only
- Do not provide actual financial advice
- Maintain professional, respectful tone
- Focus on business evaluation, not personal attacks
- Include disclaimers when appropriate
- If in roast mode, keep critiques witty but clean and business-focused"""
        
        return system_prompt + safety_note
    
    def build_developer_message(
        self, 
        shark_id: SharkId, 
        round_type: RoundType, 
        mode: Mode
    ) -> str:
        """
        Build developer instruction message for specific round and mode.
        
        Args:
            shark_id: Which shark persona
            round_type: Current round type
            mode: Serious or roast mode
            
        Returns:
            Developer instruction string
        """
        persona = self.personas.get(shark_id.value, {})
        base_developer = persona.get('developer_prompt', '')
        
        # Add round-specific instructions
        round_instructions = {
            RoundType.INITIAL: """
ROUND 1 - INITIAL REACTION:
Provide your gut reaction in 2-3 sentences. Then identify:
- 2 key business risks you see
- 2 key opportunities if executed well
State your provisional lean (lean_in/neutral/out) and confidence level.""",
            
            RoundType.INTERROGATION: """
ROUND 2 - INTERROGATION:
Ask 2-4 sharp, specific questions about:
- Unit economics and business model
- Market and competitive positioning  
- Execution risks and founder capabilities
If data is missing, make conservative assumptions and label them clearly as "Assumption: ...".""",
            
            RoundType.CROSS_TALK: """
ROUND 3 - CROSS-TALK:
Reference at least one other Shark's point by name. Either:
- Agree and build upon their insight
- Respectfully disagree with business reasoning
- Ask a follow-up question to their point
Keep it professional but engaging.""",
            
            RoundType.OFFER: """
ROUND 4 - FINAL OFFER:
Make your investment decision:
- If INVESTING: State amount (₹X), equity (Y%), implied valuation, key conditions
- If OUT: Give 1-2 crisp business reasons
- Mention any collaboration interest with other sharks
Show your valuation logic clearly."""
        }
        
        mode_instruction = ""
        if mode == Mode.ROAST:
            mode_instruction = """
ROAST MODE: You may use witty, TV-style commentary but:
- Keep it clean and family-friendly
- Focus on business critique, not personal attacks
- Use humor to highlight real business issues
- Maintain underlying respect for entrepreneurship"""
        else:
            mode_instruction = """
SERIOUS MODE: Maintain professional, supportive tone while being direct about business realities."""
        
        # Combine all instructions
        full_developer = f"""
{base_developer}

{round_instructions.get(round_type, '')}

{mode_instruction}

{self.common_prompts.get('rounds_protocol', '')}

OUTPUT FORMAT: Respond in valid JSON with these fields:
{self._get_expected_json_format(round_type)}"""
        
        return full_developer
    
    def _get_expected_json_format(self, round_type: RoundType) -> str:
        """Get expected JSON output format for round type"""
        base_fields = """
{
  "shark_id": "your_shark_id",
  "round_type": "current_round",
  "response_content": "your main response text"
}"""
        
        round_specific = {
            RoundType.INITIAL: """,
  "key_risks": ["risk1", "risk2"],
  "key_opportunities": ["opp1", "opp2"], 
  "provisional_decision": "lean_in|neutral|out",
  "confidence_level": 0.7""",
            
            RoundType.INTERROGATION: """,
  "probing_questions": ["question1", "question2"],
  "assumptions": ["Assumption: assumption1", "Assumption: assumption2"]""",
            
            RoundType.CROSS_TALK: """,
  "cross_talk_references": ["Referenced Peyush's point about...", "Built on Aman's insight..."]""",
            
            RoundType.OFFER: """,
  "decision": "invest|out|conditional",
  "amount_inr": 5000000,
  "equity_percentage": 6.0,
  "valuation_explanation": "Based on...",
  "conditions": ["condition1", "condition2"],
  "collaboration_refs": ["shark_id1", "shark_id2"]"""
        }
        
        return base_fields + round_specific.get(round_type, "")
    
    def build_user_message(
        self, 
        pitch_brief, # Can be PitchBrief object or dict
        round_type: RoundType,
        additional_context: Optional[str] = None,
        previous_shark_takes: Optional[List[SharkTake]] = None,
        cross_talk_summary: Optional[CrossTalkSummary] = None
    ) -> str:
        """
        Build user message with pitch context and round-specific data.
        
        Args:
            pitch_brief: Structured pitch information
            round_type: Current round type
            additional_context: Extra context for this round
            previous_shark_takes: Previous round responses from other sharks
            cross_talk_summary: Summary of cross-talk exchanges
            
        Returns:
            User prompt string with structured data
        """
        
        # Always include the pitch brief as structured JSON
        message_parts = [
            "BUSINESS PITCH BRIEF:",
            "```json",
            serialize_for_llm(pitch_brief),
            "```"
        ]
        
        # Add round-specific context
        if round_type == RoundType.INTERROGATION and previous_shark_takes:
            message_parts.extend([
                "\nOTHER SHARKS' INITIAL REACTIONS:",
                self._format_shark_takes_summary(previous_shark_takes)
            ])
        
        if round_type == RoundType.CROSS_TALK and previous_shark_takes:
            message_parts.extend([
                "\nPREVIOUS ROUND RESPONSES:",
                self._format_shark_takes_summary(previous_shark_takes),
                "\nCROSS-TALK CONTEXT:",
                "Reference at least one other shark's point in your response."
            ])
        
        if round_type == RoundType.OFFER:
            if previous_shark_takes:
                message_parts.extend([
                    "\nALL PREVIOUS RESPONSES:",
                    self._format_shark_takes_summary(previous_shark_takes)
                ])
            if cross_talk_summary:
                message_parts.extend([
                    "\nCROSS-TALK SUMMARY:",
                    self._format_cross_talk_summary(cross_talk_summary)
                ])
        
        # Add any additional context
        if additional_context:
            message_parts.extend([
                "\nADDITIONAL CONTEXT:",
                additional_context
            ])
        
        # Add final instruction
        message_parts.extend([
            f"\nPlease provide your {round_type.value} round response following the JSON format specified.",
            "Remember to maintain your unique perspective and investment thesis."
        ])
        
        return "\n".join(message_parts)
    
    def _format_shark_takes_summary(self, shark_takes) -> str:
        """Format shark takes for context (handles both objects and dicts)"""
        summaries = []
        for take in shark_takes:
            # Handle both dict and object formats
            if isinstance(take, dict):
                shark_id = take.get('shark_id', 'Unknown')
                if isinstance(shark_id, str):
                    shark_name = shark_id.upper()
                else:
                    shark_name = getattr(shark_id, 'value', str(shark_id)).upper()
                initial_reaction = take.get('initial_reaction', 'Response pending')
                key_risks = take.get('key_risks', [])
                key_opportunities = take.get('key_opportunities', [])
            else:
                shark_name = take.shark_id.value.upper()
                initial_reaction = take.initial_reaction or 'Response pending'
                key_risks = take.key_risks or []
                key_opportunities = take.key_opportunities or []
            
            summary = f"{shark_name}: {initial_reaction}"
            if key_risks:
                summary += f" | Risks: {', '.join(key_risks[:2])}"
            if key_opportunities:
                summary += f" | Opportunities: {', '.join(key_opportunities[:2])}"
            summaries.append(summary)
        return "\n".join(summaries)
    
    def _format_cross_talk_summary(self, cross_talk) -> str:
        """Format cross-talk summary for context (handles both objects and dicts)"""
        parts = []
        
        # Handle both dict and object formats
        if isinstance(cross_talk, dict):
            key_debates = cross_talk.get('key_debates', [])
            agreements = cross_talk.get('agreements', [])
            collaboration_signals = cross_talk.get('collaboration_signals', [])
        else:
            key_debates = getattr(cross_talk, 'key_debates', [])
            agreements = getattr(cross_talk, 'agreements', [])
            collaboration_signals = getattr(cross_talk, 'collaboration_signals', [])
        
        if key_debates:
            parts.append(f"Key Debates: {'; '.join(key_debates)}")
        if agreements:
            parts.append(f"Areas of Agreement: {'; '.join(agreements)}")
        if collaboration_signals:
            parts.append(f"Collaboration Signals: {len(collaboration_signals)} detected")
        return "\n".join(parts)
    
    def build_canonicalizer_prompt(self, raw_pitch: str, structured_fields: Dict[str, Any]) -> List[Dict[str, str]]:
        """
        Build prompt for pitch canonicalization.
        
        Args:
            raw_pitch: Raw user input
            structured_fields: Any structured form data
            
        Returns:
            List of prompt messages
        """
        system_msg = """You are a business pitch analyzer. Convert the raw pitch and any structured data into a canonical PitchBrief JSON format.

TASK: Extract and structure all business information clearly. For missing data, note what's unknown.

KEY PRINCIPLES:
- Be conservative with assumptions
- Mark uncertain information clearly  
- Categorize business type accurately
- Extract concrete metrics when available
- Note what information is missing"""
        
        user_msg = f"""
RAW PITCH:
{raw_pitch}

STRUCTURED FIELDS:
```json
{json.dumps(structured_fields, indent=2)}
```

Please analyze this pitch and return a canonical PitchBrief JSON with all available information structured clearly. Include an "unknowns" array listing what critical information is missing."""
        
        return [
            {"role": "system", "content": system_msg},
            {"role": "user", "content": user_msg}
        ]
    
    def build_scorer_prompt(
        self, 
        pitch_brief: PitchBrief, 
        all_shark_takes: List[SharkTake],
        offers: List[Any]
    ) -> List[Dict[str, str]]:
        """Build prompt for final scoring"""
        
        system_msg = """You are an expert business evaluator. Score this business idea across 4 dimensions using the shark feedback and business fundamentals.

SCORING CRITERIA (1-10 scale):
- Scalability (30%): Growth potential, operational scaling, market size
- Profitability (30%): Unit economics, path to profit, sustainable margins  
- Market Fit (25%): Customer demand, competitive position, timing
- Brand Potential (15%): Differentiation, brand building opportunity, customer loyalty

Provide scores with clear reasoning and confidence level."""
        
        # Format shark feedback for context
        shark_feedback = []
        for take in all_shark_takes:
            feedback = f"{take.shark_id.value}: {take.initial_reaction}"
            if take.key_risks:
                feedback += f" Risks: {', '.join(take.key_risks)}"
            if take.key_opportunities:
                feedback += f" Opportunities: {', '.join(take.key_opportunities)}"
            shark_feedback.append(feedback)
        
        user_msg = f"""
BUSINESS PITCH:
```json
{serialize_for_llm(pitch_brief)}
```

SHARK FEEDBACK SUMMARY:
{chr(10).join(shark_feedback)}

INVESTMENT OFFERS: {len([o for o in offers if hasattr(o, 'decision') and o.decision != 'out'])} sharks interested

Please provide scores in JSON format:
{{
  "scalability": 7,
  "profitability": 6, 
  "market_fit": 8,
  "brand_potential": 7,
  "overall_score": 7.0,
  "confidence": 0.75,
  "reasons": ["reason1", "reason2", "reason3"]
}}"""
        
        return [
            {"role": "system", "content": system_msg},
            {"role": "user", "content": user_msg}
        ]

# Global prompt builder instance
_prompt_builder: Optional[PromptBuilder] = None

def get_prompt_builder() -> PromptBuilder:
    """Get or create global prompt builder instance"""
    global _prompt_builder
    if _prompt_builder is None:
        _prompt_builder = PromptBuilder()
    return _prompt_builder

# Convenience functions
def build_shark_prompt(
    shark_id: SharkId, 
    pitch_brief, # Can be PitchBrief object or dict
    round_type: RoundType,
    mode: Mode = Mode.SERIOUS,
    **kwargs
) -> List[Dict[str, str]]:
    """Build complete prompt for shark evaluation"""
    builder = get_prompt_builder()
    
    return [
        {"role": "system", "content": builder.build_system_message(shark_id)},
        {"role": "system", "content": builder.build_developer_message(shark_id, round_type, mode)},
        {"role": "user", "content": builder.build_user_message(pitch_brief, round_type, **kwargs)}
    ]

def get_shark_style_snippets(shark_id: SharkId, mode: Mode) -> List[str]:
    """Get style snippets for a shark in specific mode"""
    builder = get_prompt_builder()
    persona = builder.personas.get(shark_id.value, {})
    style_dict = persona.get('style_snippets', {})
    
    mode_key = f"{mode.value}_mode"
    return style_dict.get(mode_key, ["Let me evaluate this business idea."])

__all__ = [
    "PromptBuilder", 
    "get_prompt_builder", 
    "build_shark_prompt", 
    "get_shark_style_snippets"
]
