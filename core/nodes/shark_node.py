"""
Shark evaluation node that processes individual shark responses.
Handles all rounds of shark evaluation with persona-specific prompting.
"""

import json
import logging
from typing import Dict, Any, Optional, List

from ..schemas import (
    SharkId, SharkTake, RoundType, Mode, PitchBrief,
    extract_assumptions, serialize_for_llm
)
from ..prompts import get_prompt_builder, build_shark_prompt
from ..safety import moderate_shark_output
from adapters import chat_with_llm

logger = logging.getLogger(__name__)

class SharkEvaluationNode:
    """
    Node that handles individual shark evaluation for any round type.
    
    Each shark runs as an independent agent with their own persona,
    evaluation criteria, and decision-making process.
    """
    
    def __init__(self, shark_id: SharkId):
        self.shark_id = shark_id
        self.prompt_builder = get_prompt_builder()
        self.persona_data = self._load_persona_data()
    
    def _load_persona_data(self) -> Dict[str, Any]:
        """Load persona data for this shark"""
        try:
            return self.prompt_builder.personas[self.shark_id.value]
        except KeyError:
            logger.warning(f"Persona data not found for {self.shark_id.value}")
            return {}
    
    def process(self, state: Dict[str, Any], round_type: RoundType) -> SharkTake:
        """
        Process shark evaluation for specific round.
        
        Args:
            state: Current pipeline state
            round_type: Which round this is (initial, interrogation, etc.)
            
        Returns:
            SharkTake object with shark's response
        """
        try:
            # Extract necessary data from state
            pitch_brief = state.get("pitch_brief")
            mode = state.get("mode", Mode.SERIOUS)
            
            if not pitch_brief:
                raise ValueError("No pitch_brief found in state")
            
            # Get context for this round
            additional_context = self._get_round_context(state, round_type)
            
            # Build shark-specific prompt
            prompt_messages = build_shark_prompt(
                shark_id=self.shark_id,
                pitch_brief=pitch_brief,
                round_type=round_type,
                mode=mode,
                additional_context=additional_context.get("context"),
                previous_shark_takes=additional_context.get("previous_takes"),
                cross_talk_summary=additional_context.get("cross_talk_summary")
            )
            
            # Get LLM response
            response = chat_with_llm(
                prompt_blocks=prompt_messages,
                temperature=0.8,  # Higher temperature for personality
                max_tokens=1500,
                use_mock=state.get("use_mock", None)
            )
            
            if response.get("success"):
                # Parse response into SharkTake
                shark_take = self._parse_shark_response(
                    response["content"], round_type, mode
                )
                
                # Apply safety moderation
                shark_take = self._moderate_shark_take(shark_take, mode)
                
                # Add metadata
                shark_take.response_time = response.get("response_time", 0.0)
                shark_take.token_usage = response.get("usage", {})
                
                logger.info(f"{self.shark_id.value} completed {round_type.value} round")
                return shark_take
                
            else:
                logger.error(f"LLM response failed for {self.shark_id.value}: {response.get('error')}")
                return self._create_fallback_response(round_type, mode, response.get('error'))
                
        except Exception as e:
            error_msg = f"Shark evaluation failed for {self.shark_id.value}: {str(e)}"
            logger.error(error_msg)
            return self._create_fallback_response(round_type, mode, error_msg)
    
    def _get_round_context(self, state: Dict[str, Any], round_type: RoundType) -> Dict[str, Any]:
        """Get context information for specific round type"""
        context = {}
        
        if round_type == RoundType.INTERROGATION:
            # Include other sharks' initial takes
            initial_round = state.get("rounds", {}).get(RoundType.INITIAL, {})
            previous_takes = list(initial_round.get("shark_takes", {}).values())
            context["previous_takes"] = previous_takes
        
        elif round_type == RoundType.CROSS_TALK:
            # Include previous round responses
            previous_takes = []
            for prev_round in [RoundType.INITIAL, RoundType.INTERROGATION]:
                round_data = state.get("rounds", {}).get(prev_round, {})
                previous_takes.extend(list(round_data.get("shark_takes", {}).values()))
            context["previous_takes"] = previous_takes
        
        elif round_type == RoundType.OFFER:
            # Include all previous responses and cross-talk summary
            previous_takes = []
            for prev_round in [RoundType.INITIAL, RoundType.INTERROGATION, RoundType.CROSS_TALK]:
                round_data = state.get("rounds", {}).get(prev_round, {})
                previous_takes.extend(list(round_data.get("shark_takes", {}).values()))
            
            context["previous_takes"] = previous_takes
            context["cross_talk_summary"] = state.get("cross_talk_summary")
        
        return context
    
    def _parse_shark_response(self, response_content: str, round_type: RoundType, mode: Mode) -> SharkTake:
        """Parse LLM response into SharkTake object"""
        
        # Try to parse as JSON first
        try:
            # Look for JSON in response
            import re
            json_match = re.search(r'\{.*\}', response_content, re.DOTALL)
            
            if json_match:
                data = json.loads(json_match.group())
                return self._create_shark_take_from_json(data, round_type, mode)
                
        except Exception as e:
            logger.warning(f"Failed to parse JSON response from {self.shark_id.value}: {e}")
        
        # Fallback to text parsing
        return self._create_shark_take_from_text(response_content, round_type, mode)
    
    def _create_shark_take_from_json(self, data: Dict[str, Any], round_type: RoundType, mode: Mode) -> SharkTake:
        """Create SharkTake from parsed JSON data"""
        
        # Extract content based on round type
        initial_reaction = data.get("response_content", "")
        if round_type == RoundType.INITIAL:
            initial_reaction = data.get("initial_reaction", initial_reaction)
        
        # Extract round-specific fields
        key_risks = data.get("key_risks", [])
        key_opportunities = data.get("key_opportunities", [])
        probing_questions = data.get("probing_questions", [])
        assumptions = data.get("assumptions", [])
        cross_talk_references = data.get("cross_talk_references", [])
        
        # Extract decision info
        provisional_decision = data.get("provisional_decision")
        confidence_level = data.get("confidence_level")
        
        return SharkTake(
            shark_id=self.shark_id,
            round_type=round_type,
            tone=mode,
            initial_reaction=initial_reaction,
            key_risks=key_risks,
            key_opportunities=key_opportunities,
            probing_questions=probing_questions,
            assumptions=assumptions,
            cross_talk_references=cross_talk_references,
            provisional_decision=provisional_decision,
            confidence_level=confidence_level
        )
    
    def _create_shark_take_from_text(self, text: str, round_type: RoundType, mode: Mode) -> SharkTake:
        """Create SharkTake from unstructured text response"""
        
        # Use the full text as initial reaction
        initial_reaction = text.strip()
        
        # Try to extract structured information using patterns
        key_risks = self._extract_list_from_text(text, ["risk", "concern", "challenge"])
        key_opportunities = self._extract_list_from_text(text, ["opportunity", "potential", "advantage"])
        probing_questions = self._extract_questions_from_text(text)
        assumptions = extract_assumptions(text)
        
        # Extract provisional decision
        provisional_decision = self._extract_decision_from_text(text)
        
        return SharkTake(
            shark_id=self.shark_id,
            round_type=round_type,
            tone=mode,
            initial_reaction=initial_reaction,
            key_risks=key_risks,
            key_opportunities=key_opportunities,
            probing_questions=probing_questions,
            assumptions=assumptions,
            provisional_decision=provisional_decision
        )
    
    def _extract_list_from_text(self, text: str, keywords: List[str]) -> List[str]:
        """Extract list items related to keywords from text"""
        items = []
        lines = text.split('\n')
        
        for line in lines:
            line_lower = line.lower()
            # Check if line contains any of the keywords
            if any(keyword in line_lower for keyword in keywords):
                # Extract the actual item (remove bullet points, numbers, etc.)
                cleaned = line.strip('- •123456789.').strip()
                if len(cleaned) > 10:  # Meaningful content
                    items.append(cleaned)
        
        return items[:3]  # Limit to top 3 items
    
    def _extract_questions_from_text(self, text: str) -> List[str]:
        """Extract questions from text"""
        import re
        
        # Find sentences ending with question marks
        questions = re.findall(r'[^.!?]*\?', text)
        
        # Clean up questions
        cleaned_questions = []
        for q in questions:
            q = q.strip()
            if len(q) > 10:  # Meaningful question
                cleaned_questions.append(q)
        
        return cleaned_questions[:4]  # Limit to 4 questions
    
    def _extract_decision_from_text(self, text: str) -> Optional[str]:
        """Extract provisional decision from text"""
        text_lower = text.lower()
        
        if any(phrase in text_lower for phrase in ["lean in", "interested", "promising"]):
            return "lean_in"
        elif any(phrase in text_lower for phrase in ["pass", "out", "not interested"]):
            return "out"
        else:
            return "neutral"
    
    def _moderate_shark_take(self, shark_take: SharkTake, mode: Mode) -> SharkTake:
        """Apply safety moderation to shark response"""
        
        # Moderate initial reaction
        if shark_take.initial_reaction:
            moderated_reaction, modifications = moderate_shark_output(
                shark_take.initial_reaction, mode, self.shark_id.value
            )
            shark_take.initial_reaction = moderated_reaction
            
            if modifications:
                logger.info(f"Moderated {self.shark_id.value} response: {modifications}")
        
        # Moderate other text fields
        for field_name in ["key_risks", "key_opportunities", "probing_questions"]:
            field_value = getattr(shark_take, field_name)
            if field_value:
                moderated_list = []
                for item in field_value:
                    moderated_item, _ = moderate_shark_output(item, mode, self.shark_id.value)
                    moderated_list.append(moderated_item)
                setattr(shark_take, field_name, moderated_list)
        
        return shark_take
    
    def _create_fallback_response(self, round_type: RoundType, mode: Mode, error: str) -> SharkTake:
        """Create fallback response when LLM fails"""
        
        # Generate basic fallback content based on shark persona
        fallback_content = self._generate_fallback_content(round_type, mode)
        
        # Log the actual error for debugging but don't show technical details to user
        logger.error(f"Fallback response for {self.shark_id.value}: {error}")
        
        return SharkTake(
            shark_id=self.shark_id,
            round_type=round_type,
            tone=mode,
            initial_reaction=fallback_content,  # Removed error message from user-facing content
            key_risks=["Requires further analysis"],
            key_opportunities=["Needs more information"],
            provisional_decision="neutral"
        )
    
    def _generate_fallback_content(self, round_type: RoundType, mode: Mode) -> str:
        """Generate persona-appropriate fallback content"""
        
        # Basic fallback responses per shark
        fallback_responses = {
            SharkId.AMAN: {
                RoundType.INITIAL: "Need to understand the brand positioning and marketing strategy better.",
                RoundType.INTERROGATION: "What's your customer acquisition cost and brand differentiation?",
                RoundType.CROSS_TALK: "Brand building is crucial for long-term success.",
                RoundType.OFFER: "Requires more clarity on brand strategy before investment decision."
            },
            SharkId.PEYUSH: {
                RoundType.INITIAL: "Customer experience and operational scalability need evaluation.",
                RoundType.INTERROGATION: "Show me your unit economics and customer retention metrics.",
                RoundType.CROSS_TALK: "Operations and customer satisfaction are key success factors.",
                RoundType.OFFER: "Need to see sustainable unit economics before investing."
            },
            SharkId.NAMITA: {
                RoundType.INITIAL: "Safety and compliance considerations are important.",
                RoundType.INTERROGATION: "What regulatory approvals and safety measures are in place?",
                RoundType.CROSS_TALK: "Compliance and safety cannot be compromised.",
                RoundType.OFFER: "Investment contingent on proper regulatory compliance."
            },
            SharkId.VINEETA: {
                RoundType.INITIAL: "Need to see clear product-market fit signals.",
                RoundType.INTERROGATION: "What's your customer retention and repeat purchase rate?",
                RoundType.CROSS_TALK: "Customer love and retention drive sustainable growth.",
                RoundType.OFFER: "Requires proven customer retention before investment."
            },
            SharkId.ANUPAM: {
                RoundType.INITIAL: "Looking for network effects and platform scalability.",
                RoundType.INTERROGATION: "Where are the network effects in this business model?",
                RoundType.CROSS_TALK: "Platform dynamics are crucial for venture-scale returns.",
                RoundType.OFFER: "Limited network effects make this challenging for my portfolio."
            },
            SharkId.ASHNEER: {
                RoundType.INITIAL: "Path to profitability needs to be clear.",
                RoundType.INTERROGATION: "Unit economics positive hain ya nahi?",
                RoundType.CROSS_TALK: "Profitability first, growth second.",
                RoundType.OFFER: "Out if unit economics don't make sense."
            }
        }
        
        shark_responses = fallback_responses.get(self.shark_id, {})
        return shark_responses.get(round_type, "Need more information to evaluate properly.")

# Convenience function to create shark nodes
def create_shark_nodes() -> Dict[SharkId, SharkEvaluationNode]:
    """Create all shark evaluation nodes"""
    return {
        shark_id: SharkEvaluationNode(shark_id)
        for shark_id in SharkId
    }

__all__ = ["SharkEvaluationNode", "create_shark_nodes"]
