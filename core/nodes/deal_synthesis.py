"""
Deal synthesis node that combines individual offers into final deal outcomes.
Processes the final synthesis step of the evaluation pipeline.
"""

import logging
from typing import Dict, Any, List, Optional
from collections import defaultdict

from ..schemas import (
    Offer, JointOffer, DealSummary, SharkId, InvestmentDecision,
    calculate_implied_valuation
)

logger = logging.getLogger(__name__)

class DealSynthesisNode:
    """
    Node that synthesizes individual shark offers into final deal recommendations.
    
    Handles:
    - Joint offer creation from compatible sharks
    - Deal recommendation based on founder preferences
    - Fallback options and alternatives
    """
    
    def __init__(self):
        # Shark collaboration compatibility matrix
        self.collaboration_compatibility = {
            SharkId.AMAN: {
                SharkId.PEYUSH: 0.8,  # Brand + Operations
                SharkId.VINEETA: 0.7,  # Both consumer-focused
                SharkId.ANUPAM: 0.5,
                SharkId.NAMITA: 0.4,
                SharkId.ASHNEER: 0.3
            },
            SharkId.PEYUSH: {
                SharkId.AMAN: 0.8,
                SharkId.ANUPAM: 0.7,  # Operations + Platform
                SharkId.VINEETA: 0.6,
                SharkId.NAMITA: 0.6,
                SharkId.ASHNEER: 0.4
            },
            SharkId.NAMITA: {
                SharkId.VINEETA: 0.7,  # Health + Consumer
                SharkId.PEYUSH: 0.6,
                SharkId.AMAN: 0.4,
                SharkId.ANUPAM: 0.3,
                SharkId.ASHNEER: 0.2
            },
            SharkId.VINEETA: {
                SharkId.AMAN: 0.7,
                SharkId.NAMITA: 0.7,
                SharkId.PEYUSH: 0.6,
                SharkId.ANUPAM: 0.4,
                SharkId.ASHNEER: 0.3
            },
            SharkId.ANUPAM: {
                SharkId.PEYUSH: 0.7,
                SharkId.AMAN: 0.5,
                SharkId.ASHNEER: 0.5,  # Both tech-focused
                SharkId.VINEETA: 0.4,
                SharkId.NAMITA: 0.3
            },
            SharkId.ASHNEER: {
                SharkId.ANUPAM: 0.5,
                SharkId.PEYUSH: 0.4,
                SharkId.AMAN: 0.3,
                SharkId.VINEETA: 0.3,
                SharkId.NAMITA: 0.2
            }
        }
    
    def process(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """
        Synthesize offers into final deal recommendation.
        
        Args:
            state: Pipeline state with all offers
            
        Returns:
            Updated state with deal summary
        """
        try:
            # Get all offers
            offers = state.get("offers", [])
            if not offers:
                logger.warning("No offers found for deal synthesis")
                state["deal_summary"] = self._create_no_deal_summary()
                return state
            
            # Analyze offers (handle both dict and object formats)
            investing_offers = []
            conditional_offers = []
            
            for o in offers:
                if isinstance(o, dict):
                    decision = o.get('decision')
                else:
                    decision = getattr(o, 'decision', None)
                
                if decision == InvestmentDecision.INVEST:
                    investing_offers.append(o)
                elif decision == InvestmentDecision.CONDITIONAL:
                    conditional_offers.append(o)
            
            # Create deal summary
            if investing_offers:
                deal_summary = self._synthesize_investment_deals(
                    investing_offers, conditional_offers, state
                )
            elif conditional_offers:
                deal_summary = self._synthesize_conditional_deals(conditional_offers)
            else:
                deal_summary = self._create_no_deal_summary()
            
            # Update state
            state["deal_summary"] = deal_summary
            
            logger.info(f"Deal synthesis completed: {deal_summary.deal_type}")
            
            return state
            
        except Exception as e:
            error_msg = f"Deal synthesis failed: {str(e)}"
            logger.error(error_msg)
            state["errors"] = state.get("errors", []) + [error_msg]
            state["deal_summary"] = self._create_no_deal_summary(error_msg)
            return state
    
    def _synthesize_investment_deals(
        self, 
        investing_offers: List[Offer],
        conditional_offers: List[Offer],
        state: Dict[str, Any]
    ) -> DealSummary:
        """Synthesize investment offers into deal recommendations"""
        
        if len(investing_offers) == 1:
            # Single shark offer
            return self._create_solo_deal(investing_offers[0], conditional_offers)
        
        elif len(investing_offers) >= 2:
            # Multiple offers - check for joint deal opportunities
            joint_deal = self._evaluate_joint_deal_opportunities(investing_offers, state)
            
            if joint_deal:
                return self._create_joint_deal(joint_deal, investing_offers)
            else:
                # Recommend best solo offer
                best_offer = self._select_best_solo_offer(investing_offers)
                return self._create_solo_deal(best_offer, conditional_offers)
        
        else:
            return self._create_no_deal_summary()
    
    def _evaluate_joint_deal_opportunities(
        self, 
        investing_offers: List[Offer], 
        state: Dict[str, Any]
    ) -> Optional[JointOffer]:
        """Evaluate if sharks can/should collaborate on a joint offer"""
        
        # Check for explicit collaboration signals
        collaboration_pairs = self._find_collaboration_signals(investing_offers, state)
        
        for shark1, shark2 in collaboration_pairs:
            offer1 = next(o for o in investing_offers if getattr(o, 'shark_id', o.get('shark_id')) == shark1)
            offer2 = next(o for o in investing_offers if getattr(o, 'shark_id', o.get('shark_id')) == shark2)
            
            # Check if joint offer makes sense
            if self._can_create_joint_offer(offer1, offer2):
                joint_offer = self._create_joint_offer_proposal(offer1, offer2)
                return joint_offer
        
        # Check for compatible offers without explicit collaboration
        for i, offer1 in enumerate(investing_offers):
            for j, offer2 in enumerate(investing_offers[i+1:], i+1):
                if self._are_offers_compatible(offer1, offer2):
                    compatibility = self.collaboration_compatibility.get(
                        getattr(offer1, 'shark_id', offer1.get('shark_id')), {}
                    ).get(getattr(offer2, 'shark_id', offer2.get('shark_id')), 0.0)
                    
                    if compatibility >= 0.6:  # High compatibility threshold
                        joint_offer = self._create_joint_offer_proposal(offer1, offer2)
                        return joint_offer
        
        return None
    
    def _find_collaboration_signals(
        self, 
        investing_offers: List[Offer], 
        state: Dict[str, Any]
    ) -> List[tuple]:
        """Find explicit collaboration signals between sharks"""
        
        collaboration_pairs = []
        
        # Check offer collaboration references
        for offer in investing_offers:
            collaboration_refs = getattr(offer, 'collaboration_refs', offer.get('collaboration_refs', []))
            if collaboration_refs:
                for ref_shark in collaboration_refs:
                    # Check if the referenced shark also has an investing offer
                    ref_offer = next(
                        (o for o in investing_offers if getattr(o, 'shark_id', o.get('shark_id')) == ref_shark), 
                        None
                    )
                    if ref_offer:
                        collaboration_pairs.append((getattr(offer, 'shark_id', offer.get('shark_id')), ref_shark))
        
        # Check cross-talk collaboration signals
        cross_talk_summary = state.get("cross_talk_summary")
        if cross_talk_summary:
            collaboration_signals = getattr(cross_talk_summary, 'collaboration_signals', cross_talk_summary.get('collaboration_signals', []))
            if collaboration_signals:
                for signal in collaboration_signals:
                    if signal.get("likelihood", 0) >= 0.6:  # High likelihood
                        sharks = signal.get("sharks", [])
                        if len(sharks) == 2:
                            shark1, shark2 = sharks
                            # Verify both sharks are investing
                            if (any(getattr(o, 'shark_id', o.get('shark_id')) == shark1 for o in investing_offers) and
                                any(getattr(o, 'shark_id', o.get('shark_id')) == shark2 for o in investing_offers)):
                                collaboration_pairs.append((shark1, shark2))
        
        return collaboration_pairs
    
    def _can_create_joint_offer(self, offer1: Offer, offer2: Offer) -> bool:
        """Check if two offers can be combined into a joint offer"""
        
        # Must both be investing
        if offer1.decision != InvestmentDecision.INVEST or offer2.decision != InvestmentDecision.INVEST:
            return False
        
        # Valuation ranges should be compatible (within 30%)
        if offer1.valuation_post_money and offer2.valuation_post_money:
            val_diff = abs(offer1.valuation_post_money - offer2.valuation_post_money)
            avg_val = (offer1.valuation_post_money + offer2.valuation_post_money) / 2
            if val_diff / avg_val > 0.3:  # More than 30% difference
                return False
        
        # Combined equity should be reasonable (not exceeding 25%)
        total_equity = (offer1.equity_percentage or 0) + (offer2.equity_percentage or 0)
        if total_equity > 25.0:
            return False
        
        return True
    
    def _are_offers_compatible(self, offer1: Offer, offer2: Offer) -> bool:
        """Check if offers are compatible for joint deal"""
        
        # Similar to _can_create_joint_offer but more lenient
        if offer1.decision != InvestmentDecision.INVEST or offer2.decision != InvestmentDecision.INVEST:
            return False
        
        # Valuation compatibility (within 50%)
        if offer1.valuation_post_money and offer2.valuation_post_money:
            val_diff = abs(offer1.valuation_post_money - offer2.valuation_post_money)
            avg_val = (offer1.valuation_post_money + offer2.valuation_post_money) / 2
            if val_diff / avg_val > 0.5:  # More than 50% difference
                return False
        
        return True
    
    def _create_joint_offer_proposal(self, offer1: Offer, offer2: Offer) -> JointOffer:
        """Create a joint offer from two compatible individual offers"""
        
        # Use the more conservative valuation
        val1 = offer1.valuation_post_money or 0
        val2 = offer2.valuation_post_money or 0
        combined_valuation = min(val1, val2) if val1 > 0 and val2 > 0 else max(val1, val2)
        
        # Combine amounts and equity
        total_amount = (offer1.amount_inr or 0) + (offer2.amount_inr or 0)
        total_equity = (offer1.equity_percentage or 0) + (offer2.equity_percentage or 0)
        
        # Individual contributions
        individual_contributions = {
            getattr(offer1, 'shark_id', offer1.get('shark_id')): {
                "amount": getattr(offer1, 'amount_inr', offer1.get('amount_inr')) or 0,
                "equity": getattr(offer1, 'equity_percentage', offer1.get('equity_percentage')) or 0
            },
            getattr(offer2, 'shark_id', offer2.get('shark_id')): {
                "amount": getattr(offer2, 'amount_inr', offer2.get('amount_inr')) or 0,
                "equity": getattr(offer2, 'equity_percentage', offer2.get('equity_percentage')) or 0
            }
        }
        
        # Combine conditions
        combined_conditions = list(set(
            (offer1.conditions or []) + (offer2.conditions or [])
        ))
        
        # Generate rationale
        rationale = self._generate_joint_offer_rationale(offer1, offer2)
        
        # Generate synergies
        synergies = self._identify_synergies(getattr(offer1, 'shark_id', offer1.get('shark_id')), getattr(offer2, 'shark_id', offer2.get('shark_id')))
        
        return JointOffer(
            participating_sharks=[getattr(offer1, 'shark_id', offer1.get('shark_id')), getattr(offer2, 'shark_id', offer2.get('shark_id'))],
            total_amount_inr=total_amount,
            total_equity_percentage=total_equity,
            individual_contributions=individual_contributions,
            combined_valuation=combined_valuation,
            rationale=rationale,
            conditions=combined_conditions,
            synergies=synergies
        )
    
    def _generate_joint_offer_rationale(self, offer1: Offer, offer2: Offer) -> str:
        """Generate rationale for joint offer"""
        
        shark1_id = getattr(offer1, 'shark_id', offer1.get('shark_id'))
        shark2_id = getattr(offer2, 'shark_id', offer2.get('shark_id'))
        
        shark1_name = shark1_id.value.title() if hasattr(shark1_id, 'value') else str(shark1_id).title()
        shark2_name = shark2_id.value.title() if hasattr(shark2_id, 'value') else str(shark2_id).title()
        
        # Get shark expertise
        expertise_map = {
            SharkId.AMAN: "brand building and marketing",
            SharkId.PEYUSH: "operations and customer experience",
            SharkId.NAMITA: "healthcare and compliance",
            SharkId.VINEETA: "consumer products and retention",
            SharkId.ANUPAM: "platform scaling and technology",
            SharkId.ASHNEER: "fintech and profitability"
        }
        
        expertise1 = expertise_map.get(shark1_id, "business expertise")
        expertise2 = expertise_map.get(shark2_id, "business expertise")
        
        return (f"Joint investment leveraging {shark1_name}'s {expertise1} "
                f"and {shark2_name}'s {expertise2} for accelerated growth.")
    
    def _identify_synergies(self, shark1: SharkId, shark2: SharkId) -> List[str]:
        """Identify synergies between two sharks"""
        
        synergy_map = {
            (SharkId.AMAN, SharkId.PEYUSH): [
                "Brand building with operational excellence",
                "Marketing strategy with scalable customer experience"
            ],
            (SharkId.AMAN, SharkId.VINEETA): [
                "Consumer brand expertise combination",
                "Marketing and product-market fit focus"
            ],
            (SharkId.PEYUSH, SharkId.ANUPAM): [
                "Operations scaling with technology platform",
                "Customer experience with network effects"
            ],
            (SharkId.NAMITA, SharkId.VINEETA): [
                "Healthcare expertise with consumer insights",
                "Compliance knowledge with customer retention"
            ],
            (SharkId.ANUPAM, SharkId.ASHNEER): [
                "Platform technology with financial expertise",
                "Scaling strategy with profitability focus"
            ]
        }
        
        # Check both directions
        synergies = synergy_map.get((shark1, shark2)) or synergy_map.get((shark2, shark1))
        return synergies or ["Complementary business expertise", "Combined network and resources"]
    
    def _select_best_solo_offer(self, investing_offers: List[Offer]) -> Offer:
        """Select the best individual offer for the founder"""
        
        def score_offer(offer: Offer) -> float:
            score = 0.0
            
            # Favor higher valuations (lower dilution)
            if offer.valuation_post_money:
                # Normalize to 0-10 scale based on reasonable valuation range
                val_score = min(10, offer.valuation_post_money / 10_000_000)
                score += val_score * 0.4
            
            # Favor larger investment amounts
            if offer.amount_inr:
                # Normalize to 0-10 scale
                amount_score = min(10, offer.amount_inr / 5_000_000)
                score += amount_score * 0.3
            
            # Favor offers with fewer conditions
            condition_penalty = len(offer.conditions or []) * 0.5
            score -= condition_penalty
            
            # Add shark-specific premiums
            shark_premiums = {
                SharkId.PEYUSH: 1.0,  # Operations expertise highly valued
                SharkId.AMAN: 0.8,   # Strong brand building
                SharkId.ANUPAM: 0.7, # Platform expertise
                SharkId.VINEETA: 0.6,
                SharkId.NAMITA: 0.5,
                SharkId.ASHNEER: 0.4  # High standards but tough terms
            }
            score += shark_premiums.get(getattr(offer, 'shark_id', offer.get('shark_id')), 0.5)
            
            return score
        
        return max(investing_offers, key=score_offer)
    
    def _create_solo_deal(self, best_offer: Offer, conditional_offers: List[Offer]) -> DealSummary:
        """Create deal summary for solo investment"""
        
        recommendations = []
        
        if conditional_offers:
            recommendations.append(
                f"{len(conditional_offers)} sharks offered conditional terms as backup options"
            )
        
        recommendations.extend([
            "Negotiate implementation timeline and milestones",
            "Clarify mentor involvement and governance terms",
            "Consider follow-on funding strategy"
        ])
        
        shark_id = getattr(best_offer, 'shark_id', best_offer.get('shark_id'))
        shark_name = shark_id.value.title() if hasattr(shark_id, 'value') else str(shark_id).title()
        
        return DealSummary(
            deal_type="solo",
            participating_sharks=[shark_id],
            total_amount_inr=getattr(best_offer, 'amount_inr', best_offer.get('amount_inr')),
            total_equity_percentage=getattr(best_offer, 'equity_percentage', best_offer.get('equity_percentage')),
            implied_valuation=getattr(best_offer, 'valuation_post_money', best_offer.get('valuation_post_money')),
            individual_offers=[best_offer],
            rationale=f"Best terms from {shark_name} with {getattr(best_offer, 'reasoning', best_offer.get('reasoning', ''))}",
            recommendations=recommendations
        )
    
    def _create_joint_deal(self, joint_offer: JointOffer, individual_offers: List[Offer]) -> DealSummary:
        """Create deal summary for joint investment"""
        
        participating_offers = [
            o for o in individual_offers 
            if getattr(o, 'shark_id', o.get('shark_id')) in joint_offer.participating_sharks
        ]
        
        recommendations = [
            "Define clear roles and responsibilities between sharks",
            "Establish governance structure for joint oversight",
            "Create milestone-based funding releases",
            "Leverage combined expertise and networks effectively"
        ]
        
        return DealSummary(
            deal_type="joint",
            participating_sharks=joint_offer.participating_sharks,
            total_amount_inr=joint_offer.total_amount_inr,
            total_equity_percentage=joint_offer.total_equity_percentage,
            implied_valuation=joint_offer.combined_valuation,
            individual_offers=participating_offers,
            joint_offer=joint_offer,
            rationale=joint_offer.rationale,
            recommendations=recommendations
        )
    
    def _synthesize_conditional_deals(self, conditional_offers: List[Offer]) -> DealSummary:
        """Create deal summary for conditional offers only"""
        
        recommendations = [
            "Address conditions to convert conditional offers to firm commitments",
            "Focus on the most achievable conditions first",
            "Consider partial funding to meet initial conditions"
        ]
        
        # Add specific recommendations based on conditions
        all_conditions = []
        for offer in conditional_offers:
            all_conditions.extend(offer.conditions or [])
        
        common_conditions = {}
        for condition in all_conditions:
            condition_lower = condition.lower()
            if "unit economics" in condition_lower:
                recommendations.append("Priority: Demonstrate positive unit economics")
            elif "traction" in condition_lower:
                recommendations.append("Priority: Show customer traction and retention")
            elif "compliance" in condition_lower:
                recommendations.append("Priority: Complete regulatory compliance")
        
        return DealSummary(
            deal_type="no_deal",
            participating_sharks=[],
            individual_offers=conditional_offers,
            rationale="Multiple conditional offers available pending milestone achievement",
            recommendations=recommendations
        )
    
    def _create_no_deal_summary(self, error_msg: Optional[str] = None) -> DealSummary:
        """Create deal summary when no investment offers exist"""
        
        if error_msg:
            rationale = f"Technical evaluation error prevented deal analysis: {error_msg}"
            recommendations = ["Retry evaluation process", "Check system configuration"]
        else:
            rationale = "No sharks made investment offers based on current business metrics"
            recommendations = [
                "Focus on improving unit economics and customer traction",
                "Strengthen business model and competitive positioning",
                "Consider addressing sharks' key concerns and risks",
                "Develop proof points for market validation",
                "Return with stronger metrics and clearer path to profitability"
            ]
        
        return DealSummary(
            deal_type="no_deal",
            participating_sharks=[],
            rationale=rationale,
            recommendations=recommendations
        )

__all__ = ["DealSynthesisNode"]
