"""
Scoring engine for AI Shark Tank system.
Implements hybrid rule-based + LLM scoring as specified in PRD.
"""

import logging
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass

from .schemas import (
    PitchBrief, SharkTake, Offer, Scores, BusinessCategory, 
    SharkId, serialize_for_llm
)
from .valuation import get_valuation_engine, UnitEconomics
from .prompts import get_prompt_builder
from adapters import chat_with_llm

logger = logging.getLogger(__name__)

@dataclass
class ScoringWeights:
    """Weights for different scoring dimensions"""
    scalability: float = 0.30
    profitability: float = 0.30
    market_fit: float = 0.25
    brand_potential: float = 0.15

class ScoringEngine:
    """
    Hybrid scoring engine combining rule-based calculations with LLM insights.
    
    Based on PRD Section 3.5: Scoring System
    """
    
    def __init__(self, weights: Optional[ScoringWeights] = None):
        self.weights = weights or ScoringWeights()
        self.valuation_engine = get_valuation_engine()
        self.prompt_builder = get_prompt_builder()
    
    def calculate_scores(
        self,
        pitch_brief: PitchBrief,
        shark_takes: List[SharkTake],
        offers: List[Offer],
        use_llm_adjustment: bool = True
    ) -> Scores:
        """
        Calculate comprehensive scores for the business idea.
        
        Args:
            pitch_brief: Structured pitch data
            shark_takes: All shark responses across rounds
            offers: Final investment offers
            use_llm_adjustment: Whether to use LLM for score adjustment
            
        Returns:
            Scores object with all dimensions and explanations
        """
        
        # Step 1: Calculate rule-based baseline scores
        rule_scores = self._calculate_rule_based_scores(pitch_brief, shark_takes, offers)
        
        # Step 2: Apply LLM adjustment if enabled
        if use_llm_adjustment:
            adjusted_scores, confidence, reasons = self._apply_llm_adjustment(
                pitch_brief, shark_takes, offers, rule_scores
            )
        else:
            adjusted_scores = rule_scores
            confidence = 0.6  # Lower confidence without LLM validation
            reasons = self._generate_rule_based_reasons(pitch_brief, rule_scores)
        
        # Step 3: Calculate overall score
        overall_score = (
            adjusted_scores["scalability"] * self.weights.scalability +
            adjusted_scores["profitability"] * self.weights.profitability +
            adjusted_scores["market_fit"] * self.weights.market_fit +
            adjusted_scores["brand_potential"] * self.weights.brand_potential
        )
        
        # Step 4: Generate shark-specific impressions
        shark_impressions = self._extract_shark_impressions(shark_takes)
        
        return Scores(
            scalability=adjusted_scores["scalability"],
            profitability=adjusted_scores["profitability"],
            market_fit=adjusted_scores["market_fit"],
            brand_potential=adjusted_scores["brand_potential"],
            overall_score=overall_score,
            confidence=confidence,
            reasons=reasons,
            shark_impressions=shark_impressions
        )
    
    def _calculate_rule_based_scores(
        self,
        pitch_brief: PitchBrief,
        shark_takes: List[SharkTake],
        offers: List[Offer]
    ) -> Dict[str, int]:
        """Calculate baseline scores using business rules"""
        
        # Scalability scoring
        scalability = self._score_scalability(pitch_brief, shark_takes)
        
        # Profitability scoring  
        profitability = self._score_profitability(pitch_brief, shark_takes)
        
        # Market fit scoring
        market_fit = self._score_market_fit(pitch_brief, shark_takes, offers)
        
        # Brand potential scoring
        brand_potential = self._score_brand_potential(pitch_brief, shark_takes)
        
        return {
            "scalability": scalability,
            "profitability": profitability,
            "market_fit": market_fit,
            "brand_potential": brand_potential
        }
    
    def _score_scalability(self, pitch_brief: PitchBrief, shark_takes: List[SharkTake]) -> int:
        """Score scalability potential (1-10)"""
        score = 5  # Start with baseline
        
        # Category-based adjustments
        category_scores = {
            BusinessCategory.SAAS: 8,      # High scalability
            BusinessCategory.MARKETPLACE: 9, # Very high scalability
            BusinessCategory.D2C: 6,       # Moderate scalability
            BusinessCategory.HEALTH: 5,    # Regulatory constraints
            BusinessCategory.FINTECH: 7,   # Good scalability
            BusinessCategory.OTHER: 5      # Unknown
        }
        score = category_scores.get(pitch_brief.category, 5)
        
        # Traction adjustments
        if pitch_brief.traction.users:
            if pitch_brief.traction.users > 10000:
                score += 2
            elif pitch_brief.traction.users > 1000:
                score += 1
        
        if pitch_brief.traction.growth_rate_monthly:
            if pitch_brief.traction.growth_rate_monthly > 0.30:  # 30%+ monthly
                score += 2
            elif pitch_brief.traction.growth_rate_monthly > 0.15:  # 15%+ monthly
                score += 1
        
        # Technology/automation potential
        if "ai" in pitch_brief.idea.lower() or "automation" in pitch_brief.idea.lower():
            score += 1
        
        # Geographic constraints
        if "global" in pitch_brief.geography.lower():
            score += 1
        elif "tier-3" in pitch_brief.geography.lower():
            score -= 1
        
        # Shark feedback analysis
        positive_scalability_signals = 0
        negative_scalability_signals = 0
        
        for take in shark_takes:
            if take.key_opportunities:
                for opp in take.key_opportunities:
                    if any(word in opp.lower() for word in ["scale", "growth", "expansion", "platform"]):
                        positive_scalability_signals += 1
            
            if take.key_risks:
                for risk in take.key_risks:
                    if any(word in risk.lower() for word in ["scale", "operational", "complexity"]):
                        negative_scalability_signals += 1
        
        # Adjust based on shark sentiment
        if positive_scalability_signals > negative_scalability_signals:
            score += 1
        elif negative_scalability_signals > positive_scalability_signals + 1:
            score -= 1
        
        return max(1, min(10, score))
    
    def _score_profitability(self, pitch_brief: PitchBrief, shark_takes: List[SharkTake]) -> int:
        """Score profitability potential (1-10)"""
        score = 5  # Start with baseline
        
        # Unit economics analysis
        try:
            unit_econ = self.valuation_engine.analyze_unit_economics(pitch_brief)
            
            if unit_econ.valid:
                score += 3  # Strong unit economics
                
                if unit_econ.ltv_cac_ratio and unit_econ.ltv_cac_ratio > 5.0:
                    score += 1  # Excellent LTV/CAC
                
                if unit_econ.payback_months and unit_econ.payback_months < 6:
                    score += 1  # Fast payback
            else:
                score -= 2  # Poor unit economics
                
        except Exception as e:
            logger.warning(f"Unit economics analysis failed: {e}")
        
        # Revenue and profitability indicators
        if pitch_brief.traction.revenue_monthly:
            if pitch_brief.traction.revenue_monthly > 500000:  # ₹5L+ monthly
                score += 2
            elif pitch_brief.traction.revenue_monthly > 100000:  # ₹1L+ monthly
                score += 1
        
        # Gross margin analysis
        if pitch_brief.costs.gross_margin:
            if pitch_brief.costs.gross_margin > 0.80:  # 80%+ margin
                score += 2
            elif pitch_brief.costs.gross_margin > 0.60:  # 60%+ margin
                score += 1
            elif pitch_brief.costs.gross_margin < 0.40:  # Below 40%
                score -= 2
        
        # Category-specific profitability expectations
        if pitch_brief.category == BusinessCategory.SAAS:
            score += 1  # SaaS typically more profitable
        elif pitch_brief.category == BusinessCategory.MARKETPLACE:
            score += 1  # High margin business model
        elif pitch_brief.category == BusinessCategory.HEALTH:
            score -= 1  # Higher compliance costs
        
        # Shark feedback on profitability
        profitability_concerns = 0
        profitability_positive = 0
        
        for take in shark_takes:
            if take.key_risks:
                for risk in take.key_risks:
                    if any(word in risk.lower() for word in ["profit", "margin", "cost", "burn", "economics"]):
                        profitability_concerns += 1
            
            if take.key_opportunities:
                for opp in take.key_opportunities:
                    if any(word in opp.lower() for word in ["profit", "margin", "revenue", "monetiz"]):
                        profitability_positive += 1
        
        if profitability_concerns > profitability_positive + 1:
            score -= 1
        elif profitability_positive > profitability_concerns:
            score += 1
        
        return max(1, min(10, score))
    
    def _score_market_fit(self, pitch_brief: PitchBrief, shark_takes: List[SharkTake], offers: List[Offer]) -> int:
        """Score product-market fit (1-10)"""
        score = 5  # Start with baseline
        
        # Customer traction signals
        if pitch_brief.traction.users:
            if pitch_brief.traction.users > 5000:
                score += 2
            elif pitch_brief.traction.users > 1000:
                score += 1
        
        # Revenue per user (proxy for willingness to pay)
        if pitch_brief.traction.users and pitch_brief.traction.revenue_monthly:
            arpu = pitch_brief.traction.revenue_monthly / pitch_brief.traction.users
            if arpu > 1000:  # ₹1000+ ARPU
                score += 2
            elif arpu > 500:  # ₹500+ ARPU
                score += 1
        
        # Growth and retention signals
        if pitch_brief.traction.growth_rate_monthly:
            if pitch_brief.traction.growth_rate_monthly > 0.25:  # 25%+ monthly
                score += 2
            elif pitch_brief.traction.growth_rate_monthly > 0.10:  # 10%+ monthly
                score += 1
        
        # Churn rate (if available)
        if pitch_brief.traction.churn_rate:
            if pitch_brief.traction.churn_rate < 0.05:  # <5% monthly churn
                score += 1
            elif pitch_brief.traction.churn_rate > 0.15:  # >15% monthly churn
                score -= 2
        
        # Competitive positioning
        num_competitors = len(pitch_brief.competitors)
        if num_competitors == 0:
            score -= 1  # No validation or untapped market
        elif num_competitors <= 3:
            score += 1  # Good positioning
        elif num_competitors > 8:
            score -= 2  # Very crowded market
        
        # Market timing and trends
        trending_keywords = ["ai", "sustainable", "health", "fintech", "d2c"]
        if any(keyword in pitch_brief.idea.lower() for keyword in trending_keywords):
            score += 1
        
        # Shark validation through offers
        investing_sharks = len([o for o in offers if o.decision == "invest"])
        if investing_sharks >= 3:
            score += 2  # Strong validation
        elif investing_sharks >= 2:
            score += 1  # Good validation
        elif investing_sharks == 0:
            score -= 2  # No shark interest
        
        # Shark feedback analysis
        market_positive = 0
        market_concerns = 0
        
        for take in shark_takes:
            if take.key_opportunities:
                for opp in take.key_opportunities:
                    if any(word in opp.lower() for word in ["market", "demand", "customer", "timing"]):
                        market_positive += 1
            
            if take.key_risks:
                for risk in take.key_risks:
                    if any(word in risk.lower() for word in ["market", "competition", "demand", "customer"]):
                        market_concerns += 1
        
        if market_positive > market_concerns:
            score += 1
        elif market_concerns > market_positive + 1:
            score -= 1
        
        return max(1, min(10, score))
    
    def _score_brand_potential(self, pitch_brief: PitchBrief, shark_takes: List[SharkTake]) -> int:
        """Score brand building potential (1-10)"""
        score = 5  # Start with baseline
        
        # Category-specific brand potential
        category_brand_scores = {
            BusinessCategory.D2C: 8,       # High brand importance
            BusinessCategory.HEALTH: 7,    # Trust and brand critical
            BusinessCategory.MARKETPLACE: 6, # Platform brand matters
            BusinessCategory.SAAS: 5,      # Feature-driven
            BusinessCategory.FINTECH: 6,   # Trust important
            BusinessCategory.OTHER: 5      # Unknown
        }
        score = category_brand_scores.get(pitch_brief.category, 5)
        
        # Customer type - B2C brands matter more
        if pitch_brief.customer_type.value in ["b2c", "mixed"]:
            score += 1
        elif pitch_brief.customer_type.value == "b2b":
            score -= 1
        
        # Price point and positioning
        if pitch_brief.pricing.price_point:
            if pitch_brief.pricing.price_point > 2000:  # Premium pricing
                score += 1
            elif pitch_brief.pricing.price_point < 500:  # Very low price
                score -= 1
        
        # Geographic reach
        if "global" in pitch_brief.geography.lower():
            score += 1
        elif "tier-1" in pitch_brief.geography.lower():
            score += 1
        
        # Differentiation indicators
        if any(word in pitch_brief.idea.lower() for word in ["unique", "first", "only", "patent"]):
            score += 1
        
        # Community and viral potential
        if any(word in pitch_brief.idea.lower() for word in ["community", "social", "sharing", "viral"]):
            score += 1
        
        # Shark feedback - especially from brand-focused sharks
        brand_feedback_score = 0
        
        for take in shark_takes:
            # Weight Aman and Vineeta's feedback higher for brand potential
            weight = 2 if take.shark_id in [SharkId.AMAN, SharkId.VINEETA] else 1
            
            if take.key_opportunities:
                for opp in take.key_opportunities:
                    if any(word in opp.lower() for word in ["brand", "marketing", "viral", "community", "story"]):
                        brand_feedback_score += weight
            
            if take.key_risks:
                for risk in take.key_risks:
                    if any(word in risk.lower() for word in ["brand", "differentiat", "commodity"]):
                        brand_feedback_score -= weight
        
        if brand_feedback_score > 2:
            score += 2
        elif brand_feedback_score > 0:
            score += 1
        elif brand_feedback_score < -2:
            score -= 2
        elif brand_feedback_score < 0:
            score -= 1
        
        return max(1, min(10, score))
    
    def _apply_llm_adjustment(
        self,
        pitch_brief: PitchBrief,
        shark_takes: List[SharkTake],
        offers: List[Offer],
        rule_scores: Dict[str, int]
    ) -> Tuple[Dict[str, int], float, List[str]]:
        """Use LLM to adjust and validate rule-based scores"""
        
        try:
            # Build scoring prompt
            prompt_messages = self.prompt_builder.build_scorer_prompt(
                pitch_brief, shark_takes, offers
            )
            
            # Add current rule-based scores for context
            context_msg = f"""
CURRENT RULE-BASED SCORES:
- Scalability: {rule_scores['scalability']}/10
- Profitability: {rule_scores['profitability']}/10  
- Market Fit: {rule_scores['market_fit']}/10
- Brand Potential: {rule_scores['brand_potential']}/10

Please review these scores and provide your assessment. You may adjust scores up or down by 1-2 points if the shark feedback suggests different insights. Focus on justifying your reasoning."""
            
            prompt_messages.append({"role": "user", "content": context_msg})
            
            # Get LLM response
            response = chat_with_llm(
                prompt_blocks=prompt_messages,
                temperature=0.3,  # Lower temperature for scoring consistency
                max_tokens=1000
            )
            
            if response.get("success"):
                adjusted_scores, confidence, reasons = self._parse_llm_scoring_response(
                    response["content"], rule_scores
                )
                return adjusted_scores, confidence, reasons
            else:
                logger.warning(f"LLM scoring failed: {response.get('error')}")
                
        except Exception as e:
            logger.error(f"LLM adjustment failed: {e}")
        
        # Fallback to rule-based scores
        return rule_scores, 0.6, self._generate_rule_based_reasons(pitch_brief, rule_scores)
    
    def _parse_llm_scoring_response(
        self, 
        response_content: str, 
        rule_scores: Dict[str, int]
    ) -> Tuple[Dict[str, int], float, List[str]]:
        """Parse LLM response for score adjustments"""
        
        try:
            import json
            import re
            
            # Try to extract JSON from response
            json_match = re.search(r'\{.*\}', response_content, re.DOTALL)
            if json_match:
                data = json.loads(json_match.group())
                
                adjusted_scores = {
                    "scalability": self._clamp_score(data.get("scalability", rule_scores["scalability"])),
                    "profitability": self._clamp_score(data.get("profitability", rule_scores["profitability"])),
                    "market_fit": self._clamp_score(data.get("market_fit", rule_scores["market_fit"])),
                    "brand_potential": self._clamp_score(data.get("brand_potential", rule_scores["brand_potential"]))
                }
                
                confidence = max(0.0, min(1.0, data.get("confidence", 0.7)))
                reasons = data.get("reasons", [])
                
                return adjusted_scores, confidence, reasons
                
        except Exception as e:
            logger.warning(f"Failed to parse LLM scoring response: {e}")
        
        # Fallback parsing - look for score mentions in text
        adjusted_scores = rule_scores.copy()
        confidence = 0.6
        reasons = ["LLM assessment completed with rule-based foundation"]
        
        return adjusted_scores, confidence, reasons
    
    def _clamp_score(self, score: Any) -> int:
        """Ensure score is valid integer between 1-10"""
        try:
            score_int = int(score)
            return max(1, min(10, score_int))
        except (ValueError, TypeError):
            return 5  # Default to middle score
    
    def _generate_rule_based_reasons(self, pitch_brief: PitchBrief, scores: Dict[str, int]) -> List[str]:
        """Generate explanations for rule-based scores"""
        reasons = []
        
        # Scalability reasoning
        if scores["scalability"] >= 8:
            reasons.append("High scalability potential due to category advantages and growth metrics")
        elif scores["scalability"] <= 3:
            reasons.append("Limited scalability due to operational constraints or market limitations")
        else:
            reasons.append("Moderate scalability with room for improvement in operations or market approach")
        
        # Profitability reasoning
        if scores["profitability"] >= 8:
            reasons.append("Strong unit economics and clear path to profitability")
        elif scores["profitability"] <= 3:
            reasons.append("Profitability concerns due to high costs or unclear revenue model")
        else:
            reasons.append("Profitability achievable with execution improvements and cost optimization")
        
        # Market fit reasoning  
        if scores["market_fit"] >= 8:
            reasons.append("Strong product-market fit evidenced by traction and customer validation")
        elif scores["market_fit"] <= 3:
            reasons.append("Market fit challenges with limited customer validation or high competition")
        else:
            reasons.append("Market opportunity exists but requires better positioning or execution")
        
        # Brand potential reasoning
        if scores["brand_potential"] >= 8:
            reasons.append("Excellent brand building opportunity with strong differentiation potential")
        elif scores["brand_potential"] <= 3:
            reasons.append("Limited brand differentiation in commodity market or B2B focus")
        else:
            reasons.append("Good brand building potential with focused marketing strategy")
        
        return reasons
    
    def _extract_shark_impressions(self, shark_takes: List[SharkTake]) -> Dict[SharkId, str]:
        """Extract key impressions from each shark"""
        impressions = {}
        
        for take in shark_takes:
            # Combine initial reaction with key insights
            impression_parts = []
            
            if take.initial_reaction:
                impression_parts.append(take.initial_reaction[:100])
            
            if take.key_opportunities:
                impression_parts.append(f"Opportunities: {', '.join(take.key_opportunities[:2])}")
            
            if take.key_risks:
                impression_parts.append(f"Risks: {', '.join(take.key_risks[:2])}")
            
            impressions[take.shark_id] = " | ".join(impression_parts)
        
        return impressions
    
    def explain_score(self, scores: Scores, detailed: bool = False) -> str:
        """
        Generate human-readable explanation of scores.
        
        Args:
            scores: Scores object to explain
            detailed: Whether to include detailed breakdown
            
        Returns:
            Formatted explanation string
        """
        explanation_parts = [
            f"Overall Score: {scores.overall_score:.1f}/10 (Confidence: {scores.confidence:.0%})"
        ]
        
        if detailed:
            explanation_parts.extend([
                "",
                "Detailed Breakdown:",
                f"• Scalability: {scores.scalability}/10 (Weight: {self.weights.scalability:.0%})",
                f"• Profitability: {scores.profitability}/10 (Weight: {self.weights.profitability:.0%})",
                f"• Market Fit: {scores.market_fit}/10 (Weight: {self.weights.market_fit:.0%})",
                f"• Brand Potential: {scores.brand_potential}/10 (Weight: {self.weights.brand_potential:.0%})"
            ])
        
        if scores.reasons:
            explanation_parts.extend([
                "",
                "Key Insights:",
                *[f"• {reason}" for reason in scores.reasons[:3]]
            ])
        
        return "\n".join(explanation_parts)

# Global scoring engine instance
_scoring_engine: Optional[ScoringEngine] = None

def get_scoring_engine() -> ScoringEngine:
    """Get or create global scoring engine instance"""
    global _scoring_engine
    if _scoring_engine is None:
        _scoring_engine = ScoringEngine()
    return _scoring_engine

__all__ = ["ScoringEngine", "ScoringWeights", "get_scoring_engine"]
