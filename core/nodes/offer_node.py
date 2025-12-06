"""
Offer node that generates investment offers from each shark.
Processes Round 4 of the evaluation pipeline.
"""

import json
import logging
from typing import Dict, Any, Optional

from ..schemas import (
    SharkId, Offer, InvestmentDecision, PitchBrief, SharkTake, 
    CrossTalkSummary, calculate_implied_valuation, Mode, RoundType
)
from ..valuation import get_valuation_engine
from ..prompts import get_prompt_builder, build_shark_prompt
from ..safety import moderate_shark_output
from adapters import chat_with_llm

logger = logging.getLogger(__name__)

class OfferNode:
    """
    Node that generates investment offers from individual sharks.
    
    Uses valuation engine and shark preferences to create realistic offers
    or provide clear reasoning for passing.
    """
    
    def __init__(self, shark_id: SharkId):
        self.shark_id = shark_id
        self.valuation_engine = get_valuation_engine()
        self.prompt_builder = get_prompt_builder()
        self.persona_data = self._load_persona_data()
    
    def _load_persona_data(self) -> Dict[str, Any]:
        """Load persona data for this shark"""
        try:
            return self.prompt_builder.personas[self.shark_id.value]
        except KeyError:
            logger.warning(f"Persona data not found for {self.shark_id.value}")
            return {}
    
    def process(self, state: Dict[str, Any]) -> Offer:
        """
        Generate investment offer for this shark.
        
        Args:
            state: Current pipeline state with all previous rounds
            
        Returns:
            Offer object with investment decision and terms
        """
        try:
            # Extract necessary data
            pitch_brief = state.get("pitch_brief")
            if not pitch_brief:
                raise ValueError("No pitch_brief found in state")
            
            # Normalize: if dict, coerce to PitchBrief for downstream engines
            if isinstance(pitch_brief, dict):
                try:
                    pitch_brief_obj = PitchBrief(**pitch_brief)
                except Exception:
                    # Some nested fields may already be dicts incompatible with types; accept as-is
                    # and rely on flexible access in prompts, but for valuation prefer object-like access
                    pitch_brief_obj = PitchBrief.model_validate(pitch_brief)  # Pydantic v2 safe path
            else:
                pitch_brief_obj = pitch_brief
            
            # Get valuation analysis
            try:
                valuation_range = self.valuation_engine.calculate_valuation(pitch_brief_obj)
            except Exception as ve:
                logger.warning(f"Valuation failed for {self.shark_id.value}: {ve}")
                # Conservative default valuation range
                from ..valuation import ValuationRange, ValuationMethod
                valuation_range = ValuationRange(
                    low=5_000_000,
                    mid=10_000_000,
                    high=20_000_000,
                    method=ValuationMethod.RISK_ADJUSTED,
                    assumptions=["Fallback valuation due to missing/invalid inputs"],
                    confidence=0.2,
                )
            
            # Get shark preferences
            offer_prefs = self.persona_data.get("offer_preferences", {})
            
            # Generate offer using valuation engine
            try:
                base_offer = self.valuation_engine.generate_shark_offer(
                    self.shark_id, pitch_brief_obj, valuation_range, offer_prefs
                )
            except Exception as ge:
                logger.warning(f"Offer term generation failed for {self.shark_id.value}: {ge}")
                # Return a consistent OUT offer instead of raising
                return self._create_fallback_offer("Insufficient data to generate investment terms")
            
            # Enhance offer with LLM-generated reasoning
            enhanced_offer = self._enhance_offer_with_llm(
                base_offer, state, pitch_brief_obj, valuation_range
            )
            
            # Robust logging for decision
            decision_text = getattr(enhanced_offer.decision, 'value', str(enhanced_offer.decision))
            logger.info(f"{self.shark_id.value} offer: {decision_text}")
            
            return enhanced_offer
            
        except Exception as e:
            error_msg = f"Offer generation failed for {self.shark_id.value}: {str(e)}"
            logger.error(error_msg)
            return self._create_fallback_offer(error_msg)
    
    def _enhance_offer_with_llm(
        self,
        base_offer: Offer,
        state: Dict[str, Any],
        pitch_brief: PitchBrief,
        valuation_range: Any
    ) -> Offer:
        """Enhance offer with LLM-generated reasoning and refinements"""
        
        try:
            # Get all previous rounds context
            previous_takes = self._get_all_previous_takes(state)
            cross_talk_summary = state.get("cross_talk_summary")
            # Normalize mode to enum
            state_mode = state.get("mode", Mode.SERIOUS)
            if isinstance(state_mode, str):
                try:
                    mode_enum = Mode(state_mode)
                except Exception:
                    mode_enum = Mode.SERIOUS
            else:
                mode_enum = state_mode
            
            # Build offer prompt with enums
            prompt_messages = build_shark_prompt(
                shark_id=self.shark_id,
                pitch_brief=pitch_brief,
                round_type=RoundType.OFFER,
                mode=mode_enum,
                previous_shark_takes=previous_takes,
                cross_talk_summary=cross_talk_summary
            )
            
            # Add valuation context
            decision_text = getattr(base_offer.decision, 'value', str(base_offer.decision))
            method_text = getattr(valuation_range.method, 'value', str(valuation_range.method))
            amount_text = f"₹{base_offer.amount_inr:,.0f}" if base_offer.amount_inr is not None else "N/A"
            equity_text = f"{base_offer.equity_percentage:.1f}%" if base_offer.equity_percentage is not None else "N/A"
            post_money_text = f"₹{base_offer.valuation_post_money:,.0f}" if base_offer.valuation_post_money is not None else "N/A"
            valuation_context = f"""
VALUATION ANALYSIS:
- Valuation Range: ₹{valuation_range.low:,.0f} - ₹{valuation_range.high:,.0f}
- Method: {method_text}
- Confidence: {valuation_range.confidence:.0%}
- Key Assumptions: {'; '.join(valuation_range.assumptions[:3])}

INITIAL OFFER CALCULATION:
- Decision: {decision_text}
- Amount: {amount_text} (if investing)
- Equity: {equity_text} (if investing)
- Implied Valuation: {post_money_text} (if investing)

Please provide your final offer decision with reasoning."""

            prompt_messages.append({"role": "user", "content": valuation_context})
            
            # Get LLM response
            response = chat_with_llm(
                prompt_blocks=prompt_messages,
                temperature=0.7,
                max_tokens=1000
            )
            
            if response.get("success"):
                # Parse LLM response and merge with base offer
                enhanced_offer = self._parse_offer_response(
                    response["content"], base_offer, pitch_brief
                )
                
                # Apply safety moderation
                enhanced_offer = self._moderate_offer(enhanced_offer, mode_enum)
                
                return enhanced_offer
            else:
                logger.warning(f"LLM offer enhancement failed for {self.shark_id.value}")
                return base_offer
                
        except Exception as e:
            logger.error(f"Offer enhancement failed: {e}")
            return base_offer
    
    def _get_all_previous_takes(self, state: Dict[str, Any]) -> list:
        """Get all shark takes from previous rounds"""
        all_takes = []
        
        for round_type in ["initial", "interrogation", "cross_talk"]:
            round_data = state.get("rounds", {}).get(round_type, {})
            shark_takes = round_data.get("shark_takes", {})
            all_takes.extend(list(shark_takes.values()))
        
        return all_takes
    
    def _parse_offer_response(
        self, 
        response_content: str, 
        base_offer: Offer,
        pitch_brief: PitchBrief
    ) -> Offer:
        """Parse LLM response and merge with base offer"""
        
        try:
            # Try to extract JSON from response
            import re
            json_match = re.search(r'\{.*\}', response_content, re.DOTALL)
            
            if json_match:
                data = json.loads(json_match.group())
                
                # Extract offer data
                decision = self._parse_decision(data.get("decision", base_offer.decision))
                
                # If investing, extract financial terms
                if decision == InvestmentDecision.INVEST:
                    amount = data.get("amount_inr", base_offer.amount_inr)
                    equity = data.get("equity_percentage", base_offer.equity_percentage)
                    
                    # Recalculate valuation
                    if amount and equity:
                        post_money = calculate_implied_valuation(amount, equity)
                        pre_money = post_money - amount
                    else:
                        post_money = base_offer.valuation_post_money
                        pre_money = base_offer.valuation_pre_money
                    
                    # Extract other terms
                    conditions = data.get("conditions", base_offer.conditions or [])
                    collaboration_refs = self._parse_collaboration_refs(
                        data.get("collaboration_refs", [])
                    )
                    
                    return Offer(
                        shark_id=self.shark_id,
                        decision=decision,
                        amount_inr=amount,
                        equity_percentage=equity,
                        valuation_pre_money=pre_money,
                        valuation_post_money=post_money,
                        valuation_explanation=data.get(
                            "valuation_explanation", 
                            base_offer.valuation_explanation
                        ),
                        conditions=conditions,
                        reasoning=data.get("reasoning", response_content[:200]),
                        collaboration_refs=collaboration_refs,
                        confidence=data.get("confidence", 0.7)
                    )
                else:
                    # Not investing
                    return Offer(
                        shark_id=self.shark_id,
                        decision=decision,
                        reasoning=data.get("reasoning", response_content[:200]),
                        confidence=data.get("confidence", 0.8)
                    )
                    
        except Exception as e:
            logger.warning(f"Failed to parse offer JSON: {e}")
        
        # Fallback: update base offer with text reasoning
        enhanced_offer = base_offer
        enhanced_offer.reasoning = response_content[:200]
        return enhanced_offer
    
    def _parse_decision(self, decision_value: Any) -> InvestmentDecision:
        """Parse investment decision from various formats"""
        if isinstance(decision_value, InvestmentDecision):
            return decision_value
        
        if isinstance(decision_value, str):
            decision_lower = decision_value.lower()
            if decision_lower in ["invest", "yes", "in"]:
                return InvestmentDecision.INVEST
            elif decision_lower in ["out", "pass", "no"]:
                return InvestmentDecision.OUT
            elif decision_lower in ["conditional", "maybe"]:
                return InvestmentDecision.CONDITIONAL
        
        return InvestmentDecision.OUT  # Default to out
    
    def _parse_collaboration_refs(self, collab_data: Any) -> list:
        """Parse collaboration references"""
        if not collab_data:
            return []
        
        if isinstance(collab_data, list):
            return [self._parse_shark_id(ref) for ref in collab_data]
        elif isinstance(collab_data, str):
            # Try to extract shark names from string
            shark_refs = []
            for shark_id in SharkId:
                if shark_id.value in collab_data.lower():
                    shark_refs.append(shark_id)
            return shark_refs
        
        return []
    
    def _parse_shark_id(self, shark_ref: Any) -> Optional[SharkId]:
        """Parse shark ID from reference"""
        if isinstance(shark_ref, SharkId):
            return shark_ref
        
        if isinstance(shark_ref, str):
            shark_ref_lower = shark_ref.lower()
            for shark_id in SharkId:
                if shark_id.value in shark_ref_lower:
                    return shark_id
        
        return None
    
    def _moderate_offer(self, offer: Offer, mode: "Mode") -> Offer:
        """Apply safety moderation to offer"""
        
        if offer.reasoning:
            moderated_reasoning, modifications = moderate_shark_output(
                offer.reasoning, mode, self.shark_id.value
            )
            offer.reasoning = moderated_reasoning
            
            if modifications:
                logger.info(f"Moderated {self.shark_id.value} offer reasoning: {modifications}")
        
        if offer.valuation_explanation:
            moderated_explanation, _ = moderate_shark_output(
                offer.valuation_explanation, mode, self.shark_id.value
            )
            offer.valuation_explanation = moderated_explanation
        
        return offer
    
    def _create_fallback_offer(self, error_msg: str) -> Offer:
        """Create fallback offer when processing fails"""
        
        # Generate basic fallback based on shark persona
        fallback_reasoning = self._generate_fallback_reasoning()
        
        return Offer(
            shark_id=self.shark_id,
            decision=InvestmentDecision.OUT,
            reasoning=f"{fallback_reasoning} (Note: Technical evaluation error occurred)",
            confidence=0.3
        )
    
    def _generate_fallback_reasoning(self) -> str:
        """Generate persona-appropriate fallback reasoning"""
        
        fallback_reasons = {
            SharkId.AMAN: "Need more clarity on brand positioning and customer acquisition strategy",
            SharkId.PEYUSH: "Require better understanding of unit economics and operational scalability",
            SharkId.NAMITA: "Insufficient information about regulatory compliance and safety measures",
            SharkId.VINEETA: "Need to see stronger product-market fit and customer retention signals",
            SharkId.ANUPAM: "Limited network effects and platform scalability for venture investment",
            SharkId.ASHNEER: "Unit economics and path to profitability not convincing enough"
        }
        
        return fallback_reasons.get(
            self.shark_id, 
            "Require additional information for investment decision"
        )

# Convenience function to create all offer nodes
def create_offer_nodes() -> Dict[SharkId, OfferNode]:
    """Create offer nodes for all sharks"""
    return {
        shark_id: OfferNode(shark_id)
        for shark_id in SharkId
    }

__all__ = ["OfferNode", "create_offer_nodes"]
