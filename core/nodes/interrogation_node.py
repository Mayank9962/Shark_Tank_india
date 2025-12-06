"""
Interrogation node that aggregates shark questions and resolves missing information.
Processes Round 2 of the evaluation pipeline.
"""

import logging
from typing import Dict, Any, List, Set
from collections import defaultdict

from ..schemas import (
    SharkTake, InterrogationSummary, RoundType, SharkId, PitchBrief,
    extract_assumptions
)

logger = logging.getLogger(__name__)

class InterrogationNode:
    """
    Node that processes interrogation round results and resolves missing information.
    
    Responsibilities:
    - Aggregate questions from all sharks
    - Identify patterns in questioning
    - Generate assumptions for missing data
    - Create summary for next round
    """
    
    def __init__(self):
        self.question_categories = {
            "unit_economics": ["cac", "ltv", "payback", "margin", "cost", "economics"],
            "traction": ["users", "growth", "revenue", "customers", "retention"],
            "market": ["market", "competition", "competitive", "tam", "positioning"],
            "operations": ["operational", "scale", "logistics", "supply", "process"],
            "technology": ["tech", "platform", "system", "infrastructure", "automation"],
            "regulatory": ["regulatory", "compliance", "approval", "legal", "certification"],
            "team": ["team", "founder", "experience", "background", "execution"],
            "financial": ["funding", "capital", "investment", "runway", "burn"]
        }
    
    def process(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """
        Process interrogation round and generate summary.
        
        Args:
            state: Pipeline state with shark takes from interrogation round
            
        Returns:
            Updated state with interrogation summary
        """
        try:
            # Get shark takes from interrogation round
            interrogation_round = state.get("rounds", {}).get(RoundType.INTERROGATION, {})
            shark_takes = interrogation_round.get("shark_takes", {})
            
            if not shark_takes:
                logger.warning("No shark takes found for interrogation round")
                return state
            
            # Process the interrogation data
            interrogation_summary = self._create_interrogation_summary(
                list(shark_takes.values()),
                state.get("pitch_brief")
            )
            
            # Update state
            state["interrogation_summary"] = interrogation_summary
            
            logger.info(f"Interrogation summary created with {len(interrogation_summary.merged_questions)} questions")
            
            return state
            
        except Exception as e:
            error_msg = f"Interrogation processing failed: {str(e)}"
            logger.error(error_msg)
            state["errors"] = state.get("errors", []) + [error_msg]
            return state
    
    def _create_interrogation_summary(
        self, 
        shark_takes: List[SharkTake], 
        pitch_brief: PitchBrief
    ) -> InterrogationSummary:
        """Create comprehensive interrogation summary"""
        
        # Collect all questions from sharks
        all_questions = []
        all_assumptions = []
        shark_focus_areas = {}
        
        for take in shark_takes:
            # Handle both dict and object formats
            if isinstance(take, dict):
                probing_questions = take.get('probing_questions', [])
                assumptions = take.get('assumptions', [])
                shark_id = take.get('shark_id', 'unknown')
            else:
                probing_questions = getattr(take, 'probing_questions', [])
                assumptions = getattr(take, 'assumptions', [])
                shark_id = getattr(take, 'shark_id', 'unknown')
            
            if probing_questions:
                all_questions.extend(probing_questions)
            
            if assumptions:
                all_assumptions.extend(assumptions)
            
            # Categorize shark's focus areas
            shark_focus_areas[shark_id] = self._categorize_shark_focus(take)
        
        # Merge and deduplicate questions
        merged_questions = self._merge_questions(all_questions)
        
        # Resolve missing information with assumptions
        missing_info_resolutions = self._resolve_missing_information(
            merged_questions, all_assumptions, pitch_brief
        )
        
        # Generate consolidated assumptions
        consolidated_assumptions = self._consolidate_assumptions(all_assumptions)
        
        return InterrogationSummary(
            merged_questions=merged_questions,
            missing_info_resolutions=missing_info_resolutions,
            assumptions_made=consolidated_assumptions,
            shark_focus_areas=shark_focus_areas
        )
    
    def _categorize_shark_focus(self, shark_take) -> List[str]:
        """Categorize what areas a shark is focusing on (handles both objects and dicts)"""
        focus_areas = []
        
        # Handle both dict and object formats
        if isinstance(shark_take, dict):
            initial_reaction = shark_take.get('initial_reaction', '')
            probing_questions = shark_take.get('probing_questions', [])
            key_risks = shark_take.get('key_risks', [])
            key_opportunities = shark_take.get('key_opportunities', [])
        else:
            initial_reaction = getattr(shark_take, 'initial_reaction', '') or ''
            probing_questions = getattr(shark_take, 'probing_questions', []) or []
            key_risks = getattr(shark_take, 'key_risks', []) or []
            key_opportunities = getattr(shark_take, 'key_opportunities', []) or []
        
        # Analyze questions and content
        all_content = " ".join([
            initial_reaction,
            " ".join(probing_questions),
            " ".join(key_risks),
            " ".join(key_opportunities)
        ]).lower()
        
        # Check which categories the content falls into
        for category, keywords in self.question_categories.items():
            if any(keyword in all_content for keyword in keywords):
                focus_areas.append(category)
        
        return focus_areas
    
    def _merge_questions(self, all_questions: List[str]) -> List[str]:
        """Merge and deduplicate questions while preserving important ones"""
        
        if not all_questions:
            return []
        
        # Group similar questions
        question_groups = self._group_similar_questions(all_questions)
        
        # Select best representative from each group
        merged_questions = []
        for group in question_groups:
            # Pick the most specific and clear question
            best_question = self._select_best_question(group)
            merged_questions.append(best_question)
        
        # Sort by importance/category
        return self._sort_questions_by_importance(merged_questions)
    
    def _group_similar_questions(self, questions: List[str]) -> List[List[str]]:
        """Group similar questions together"""
        groups = []
        used_questions = set()
        
        for question in questions:
            if question in used_questions:
                continue
            
            # Start new group with this question
            current_group = [question]
            used_questions.add(question)
            
            # Find similar questions
            for other_question in questions:
                if other_question in used_questions:
                    continue
                
                if self._are_questions_similar(question, other_question):
                    current_group.append(other_question)
                    used_questions.add(other_question)
            
            groups.append(current_group)
        
        return groups
    
    def _are_questions_similar(self, q1: str, q2: str) -> bool:
        """Check if two questions are asking about similar things"""
        
        # Simple similarity check based on keywords
        q1_words = set(q1.lower().split())
        q2_words = set(q2.lower().split())
        
        # Remove common question words
        common_words = {"what", "how", "where", "when", "why", "is", "are", "the", "your"}
        q1_words -= common_words
        q2_words -= common_words
        
        # Check overlap
        if len(q1_words) == 0 or len(q2_words) == 0:
            return False
        
        overlap = len(q1_words.intersection(q2_words))
        min_words = min(len(q1_words), len(q2_words))
        
        # Consider similar if >50% overlap
        return overlap / min_words > 0.5
    
    def _select_best_question(self, question_group: List[str]) -> str:
        """Select the best question from a group of similar questions"""
        
        if len(question_group) == 1:
            return question_group[0]
        
        # Scoring criteria
        def score_question(q: str) -> float:
            score = 0.0
            q_lower = q.lower()
            
            # Prefer specific questions
            specific_terms = ["exactly", "specifically", "precise", "detailed"]
            if any(term in q_lower for term in specific_terms):
                score += 2.0
            
            # Prefer questions with business metrics
            business_terms = ["revenue", "cost", "margin", "users", "growth", "retention"]
            score += sum(1.0 for term in business_terms if term in q_lower)
            
            # Prefer shorter, clearer questions
            if len(q) < 100:
                score += 1.0
            
            # Penalize vague questions
            vague_terms = ["generally", "overall", "basically"]
            score -= sum(0.5 for term in vague_terms if term in q_lower)
            
            return score
        
        # Return highest scoring question
        return max(question_group, key=score_question)
    
    def _sort_questions_by_importance(self, questions: List[str]) -> List[str]:
        """Sort questions by business importance"""
        
        # Importance weights for different categories
        importance_weights = {
            "unit_economics": 10,
            "traction": 9,
            "financial": 8,
            "market": 7,
            "operations": 6,
            "technology": 5,
            "regulatory": 4,
            "team": 3
        }
        
        def get_question_importance(q: str) -> float:
            q_lower = q.lower()
            max_weight = 0
            
            for category, keywords in self.question_categories.items():
                if any(keyword in q_lower for keyword in keywords):
                    weight = importance_weights.get(category, 1)
                    max_weight = max(max_weight, weight)
            
            return max_weight
        
        return sorted(questions, key=get_question_importance, reverse=True)
    
    def _resolve_missing_information(
        self, 
        questions: List[str], 
        assumptions: List[str],
        pitch_brief  # Can be PitchBrief object or dict
    ) -> Dict[str, str]:
        """Generate resolutions for missing information"""
        
        resolutions = {}
        
        # Analyze what information is being asked for
        for question in questions:
            question_lower = question.lower()
            
            # Handle both dict and object formats
            if isinstance(pitch_brief, dict):
                costs = pitch_brief.get('costs', {})
                traction = pitch_brief.get('traction', {})
                category = pitch_brief.get('category', 'other')
                if hasattr(category, 'value'):
                    category_value = category.value
                else:
                    category_value = str(category)
            else:
                costs = getattr(pitch_brief, 'costs', {})
                traction = getattr(pitch_brief, 'traction', {})
                category_value = getattr(pitch_brief.category, 'value', 'other')
            
            # Unit economics questions
            if any(term in question_lower for term in ["cac", "customer acquisition cost"]):
                cogs_percentage = costs.get('cogs_percentage') if isinstance(costs, dict) else getattr(costs, 'cogs_percentage', None)
                if not cogs_percentage:
                    resolutions["customer_acquisition_cost"] = "Assumption: ₹500-800 for D2C, ₹15,000 for B2B"
            
            if any(term in question_lower for term in ["ltv", "lifetime value"]):
                revenue_monthly = traction.get('revenue_monthly') if isinstance(traction, dict) else getattr(traction, 'revenue_monthly', None)
                if not revenue_monthly:
                    resolutions["customer_lifetime_value"] = "Assumption: 3-5x CAC for sustainable business"
            
            if any(term in question_lower for term in ["margin", "gross margin"]):
                gross_margin = costs.get('gross_margin') if isinstance(costs, dict) else getattr(costs, 'gross_margin', None)
                if not gross_margin:
                    category_margins = {
                        "saas": "Assumption: 80-85% gross margin typical for SaaS",
                        "d2c": "Assumption: 60-70% gross margin for D2C",
                        "marketplace": "Assumption: 15-25% take rate"
                    }
                    resolutions["gross_margin"] = category_margins.get(category_value.lower(), "Assumption: 40-60% gross margin")
            
            # Traction questions
            if any(term in question_lower for term in ["users", "customers"]):
                users = traction.get('users') if isinstance(traction, dict) else getattr(traction, 'users', None)
                if not users:
                    resolutions["user_base"] = "Assumption: Early stage with <1000 users based on description"
            
            if any(term in question_lower for term in ["revenue", "sales"]):
                revenue_monthly = traction.get('revenue_monthly') if isinstance(traction, dict) else getattr(traction, 'revenue_monthly', None)
                if not revenue_monthly:
                    resolutions["revenue"] = "Assumption: Pre-revenue or <₹1L monthly based on stage"
            
            if any(term in question_lower for term in ["growth", "growth rate"]):
                growth_rate = traction.get('growth_rate_monthly') if isinstance(traction, dict) else getattr(traction, 'growth_rate_monthly', None)
                if not growth_rate:
                    resolutions["growth_rate"] = "Assumption: 10-20% monthly growth typical for early stage"
            
            # Market questions
            if any(term in question_lower for term in ["market size", "tam"]):
                resolutions["market_size"] = f"Assumption: Large addressable market for {category_value} in India"
            
            if any(term in question_lower for term in ["competition", "competitors"]):
                competitors = pitch_brief.get('competitors', []) if isinstance(pitch_brief, dict) else getattr(pitch_brief, 'competitors', [])
                if not competitors:
                    resolutions["competitive_landscape"] = "Assumption: Moderate competition with differentiation opportunity"
        
        return resolutions
    
    def _consolidate_assumptions(self, all_assumptions: List[str]) -> List[str]:
        """Consolidate and deduplicate assumptions"""
        
        if not all_assumptions:
            return []
        
        # Remove duplicates while preserving order
        seen = set()
        consolidated = []
        
        for assumption in all_assumptions:
            # Normalize assumption text
            normalized = assumption.lower().strip()
            if normalized not in seen:
                seen.add(normalized)
                consolidated.append(assumption)
        
        # Limit to most important assumptions
        return consolidated[:10]

__all__ = ["InterrogationNode"]
