"""
Cross-talk node that facilitates shark-to-shark interactions and debates.
Processes Round 3 of the evaluation pipeline.
"""

import logging
from typing import Dict, Any, List, Optional
from collections import defaultdict

from ..schemas import (
    SharkTake, CrossTalkSummary, CrossTalkExchange, RoundType, SharkId,
    PitchBrief
)

logger = logging.getLogger(__name__)

class CrossTalkNode:
    """
    Node that processes cross-talk round and generates interaction summary.
    
    Identifies:
    - Agreements between sharks
    - Disagreements and debates
    - Collaboration opportunities
    - Key themes and conflicts
    """
    
    def __init__(self):
        # Shark expertise areas for collaboration detection
        self.shark_expertise = {
            SharkId.AMAN: ["brand", "marketing", "d2c", "consumer"],
            SharkId.PEYUSH: ["operations", "customer", "retail", "scaling"],
            SharkId.NAMITA: ["health", "regulatory", "compliance", "sustainability"],
            SharkId.VINEETA: ["beauty", "consumer", "retention", "pmf"],
            SharkId.ANUPAM: ["platform", "network", "saas", "marketplace"],
            SharkId.ASHNEER: ["fintech", "profitability", "unit_economics", "b2b"]
        }
        
        # Common collaboration patterns
        self.collaboration_patterns = {
            "brand_operations": [SharkId.AMAN, SharkId.PEYUSH],
            "health_consumer": [SharkId.NAMITA, SharkId.VINEETA],
            "platform_operations": [SharkId.ANUPAM, SharkId.PEYUSH],
            "marketing_fintech": [SharkId.AMAN, SharkId.ASHNEER]
        }
    
    def process(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """
        Process cross-talk round and generate summary.
        
        Args:
            state: Pipeline state with shark takes from cross-talk round
            
        Returns:
            Updated state with cross-talk summary
        """
        try:
            # Get shark takes from cross-talk round
            cross_talk_round = state.get("rounds", {}).get(RoundType.CROSS_TALK, {})
            shark_takes = cross_talk_round.get("shark_takes", {})
            
            if not shark_takes:
                logger.warning("No shark takes found for cross-talk round")
                return state
            
            # Also get previous rounds for context
            previous_takes = self._get_previous_takes(state)
            
            # Create cross-talk summary
            cross_talk_summary = self._create_cross_talk_summary(
                list(shark_takes.values()),
                previous_takes,
                state.get("pitch_brief")
            )
            
            # Update state
            state["cross_talk_summary"] = cross_talk_summary
            
            logger.info(f"Cross-talk summary created with {len(cross_talk_summary.exchanges)} exchanges")
            
            return state
            
        except Exception as e:
            error_msg = f"Cross-talk processing failed: {str(e)}"
            logger.error(error_msg)
            state["errors"] = state.get("errors", []) + [error_msg]
            return state
    
    def _get_previous_takes(self, state: Dict[str, Any]) -> List[SharkTake]:
        """Get all shark takes from previous rounds"""
        previous_takes = []
        
        for round_type in [RoundType.INITIAL, RoundType.INTERROGATION]:
            round_data = state.get("rounds", {}).get(round_type, {})
            shark_takes = round_data.get("shark_takes", {})
            previous_takes.extend(list(shark_takes.values()))
        
        return previous_takes
    
    def _create_cross_talk_summary(
        self,
        cross_talk_takes: List[SharkTake],
        previous_takes: List[SharkTake],
        pitch_brief: PitchBrief
    ) -> CrossTalkSummary:
        """Create comprehensive cross-talk summary"""
        
        # Analyze cross-talk exchanges
        exchanges = self._analyze_exchanges(cross_talk_takes, previous_takes)
        
        # Identify agreements and disagreements
        agreements, disagreements = self._identify_consensus_and_conflicts(
            cross_talk_takes, previous_takes
        )
        
        # Detect collaboration signals
        collaboration_signals = self._detect_collaboration_signals(
            cross_talk_takes, pitch_brief
        )
        
        # Extract key debate topics
        key_debates = self._extract_key_debates(exchanges, disagreements)
        
        return CrossTalkSummary(
            exchanges=exchanges,
            agreements=agreements,
            disagreements=disagreements,
            collaboration_signals=collaboration_signals,
            key_debates=key_debates
        )
    
    def _analyze_exchanges(
        self, 
        cross_talk_takes: List[SharkTake], 
        previous_takes: List[SharkTake]
    ) -> List[CrossTalkExchange]:
        """Analyze individual cross-talk exchanges between sharks"""
        
        exchanges = []
        
        for take in cross_talk_takes:
            # Handle both dict and object formats
            if isinstance(take, dict):
                cross_talk_references = take.get('cross_talk_references', [])
            else:
                cross_talk_references = getattr(take, 'cross_talk_references', [])
            
            if not cross_talk_references:
                continue
            
            for reference in cross_talk_references:
                # Parse the reference to identify which shark and what type
                referenced_shark, exchange_type = self._parse_cross_talk_reference(reference)
                
                if referenced_shark:
                    # Handle both dict and object formats for shark_id
                    if isinstance(take, dict):
                        initiating_shark = take.get('shark_id')
                        if hasattr(initiating_shark, 'value'):
                            initiating_shark = initiating_shark
                        else:
                            # Try to convert string to SharkId
                            initiating_shark = self._parse_shark_id_from_string(str(initiating_shark))
                    else:
                        initiating_shark = take.shark_id
                    
                    if initiating_shark:
                        exchange = CrossTalkExchange(
                            initiating_shark=initiating_shark,
                            referenced_shark=referenced_shark,
                            exchange_type=exchange_type,
                            content=reference
                        )
                        exchanges.append(exchange)
        
        return exchanges
    
    def _parse_cross_talk_reference(self, reference: str) -> tuple[Optional[SharkId], str]:
        """Parse cross-talk reference to identify shark and exchange type"""
        
        reference_lower = reference.lower()
        
        # Identify which shark is being referenced
        referenced_shark = None
        for shark_id in SharkId:
            shark_name = shark_id.value
            if shark_name in reference_lower:
                referenced_shark = shark_id
                break
        
        # Classify exchange type
        exchange_type = "question"  # default
        
        if any(word in reference_lower for word in ["agree", "exactly", "right", "correct"]):
            exchange_type = "agreement"
        elif any(word in reference_lower for word in ["disagree", "however", "but", "wrong", "not"]):
            exchange_type = "disagreement"
        elif any(word in reference_lower for word in ["together", "collaborate", "partner", "team up"]):
            exchange_type = "collaboration"
        elif "?" in reference:
            exchange_type = "question"
        
        return referenced_shark, exchange_type
    
    def _identify_consensus_and_conflicts(
        self,
        cross_talk_takes: List[SharkTake],
        previous_takes: List[SharkTake]
    ) -> tuple[List[str], List[str]]:
        """Identify areas of agreement and disagreement"""
        
        agreements = []
        disagreements = []
        
        # Analyze themes across all takes
        all_takes = previous_takes + cross_talk_takes
        theme_opinions = self._extract_theme_opinions(all_takes)
        
        # Find consensus topics
        for theme, opinions in theme_opinions.items():
            if len(opinions) >= 2:  # At least 2 sharks commenting
                positive_count = sum(1 for opinion in opinions if opinion["sentiment"] == "positive")
                negative_count = sum(1 for opinion in opinions if opinion["sentiment"] == "negative")
                
                if positive_count >= 2 and negative_count == 0:
                    agreements.append(f"Sharks agree on {theme}")
                elif negative_count >= 2 and positive_count == 0:
                    agreements.append(f"Sharks have concerns about {theme}")
                elif positive_count >= 1 and negative_count >= 1:
                    disagreements.append(f"Mixed opinions on {theme}")
        
        # Analyze direct cross-talk disagreements
        for take in cross_talk_takes:
            # Handle both dict and object formats
            if isinstance(take, dict):
                cross_talk_references = take.get('cross_talk_references', [])
                shark_id = take.get('shark_id', 'unknown')
                if hasattr(shark_id, 'value'):
                    shark_name = shark_id.value
                else:
                    shark_name = str(shark_id)
            else:
                cross_talk_references = getattr(take, 'cross_talk_references', []) or []
                shark_name = getattr(take.shark_id, 'value', str(take.shark_id))
            
            for reference in cross_talk_references:
                if any(word in reference.lower() for word in ["disagree", "wrong", "not convinced"]):
                    disagreements.append(f"{shark_name} disagrees with referenced point")
        
        return agreements[:5], disagreements[:5]  # Limit to top 5 each
    
    def _extract_theme_opinions(self, all_takes: List[SharkTake]) -> Dict[str, List[Dict[str, Any]]]:
        """Extract opinions on different business themes"""
        
        themes = {
            "market_opportunity": ["market", "opportunity", "demand", "timing"],
            "business_model": ["model", "revenue", "monetization", "pricing"],
            "execution_risk": ["execution", "team", "capability", "experience"],
            "scalability": ["scale", "growth", "expansion", "platform"],
            "competition": ["competitive", "competitors", "differentiation"],
            "unit_economics": ["economics", "margin", "cac", "ltv", "profitability"]
        }
        
        theme_opinions = defaultdict(list)
        
        for take in all_takes:
            # Handle both dict and object formats
            if isinstance(take, dict):
                key_opportunities = take.get('key_opportunities', [])
                key_risks = take.get('key_risks', [])
                shark_id = take.get('shark_id', 'unknown')
            else:
                key_opportunities = getattr(take, 'key_opportunities', []) or []
                key_risks = getattr(take, 'key_risks', []) or []
                shark_id = getattr(take, 'shark_id', 'unknown')
            
            # Analyze opportunities (positive sentiment)
            for opportunity in key_opportunities:
                for theme, keywords in themes.items():
                    if any(keyword in opportunity.lower() for keyword in keywords):
                        theme_opinions[theme].append({
                            "shark": shark_id,
                            "sentiment": "positive",
                            "content": opportunity
                        })
            
            # Analyze risks (negative sentiment)
            for risk in key_risks:
                for theme, keywords in themes.items():
                    if any(keyword in risk.lower() for keyword in keywords):
                        theme_opinions[theme].append({
                            "shark": shark_id,
                            "sentiment": "negative",
                            "content": risk
                        })
        
        return theme_opinions
    
    def _detect_collaboration_signals(
        self,
        cross_talk_takes: List[SharkTake],
        pitch_brief: PitchBrief
    ) -> List[Dict[str, Any]]:
        """Detect potential shark collaboration opportunities"""
        
        collaboration_signals = []
        
        # Check for explicit collaboration mentions
        for take in cross_talk_takes:
            # Handle both dict and object formats
            if isinstance(take, dict):
                cross_talk_references = take.get('cross_talk_references', [])
                shark_id = take.get('shark_id', 'unknown')
            else:
                cross_talk_references = getattr(take, 'cross_talk_references', []) or []
                shark_id = getattr(take, 'shark_id', 'unknown')
            
            for reference in cross_talk_references:
                if any(word in reference.lower() for word in ["together", "collaborate", "partner", "team"]):
                    # Try to identify the collaboration partners
                    partners = [shark_id]
                    for shark_id_enum in SharkId:
                        if shark_id_enum.value in reference.lower() and shark_id_enum != shark_id:
                            partners.append(shark_id_enum)
                    
                    if len(partners) >= 2:
                        collaboration_signals.append({
                            "type": "explicit",
                            "sharks": partners,
                            "context": reference,
                            "likelihood": 0.8
                        })
        
        # Check for complementary expertise patterns
        participating_sharks = []
        for take in cross_talk_takes:
            if isinstance(take, dict):
                shark_id = take.get('shark_id')
                if hasattr(shark_id, 'value'):
                    participating_sharks.append(shark_id)
                else:
                    # Try to parse shark_id from string
                    parsed_shark = self._parse_shark_id_from_string(str(shark_id))
                    if parsed_shark:
                        participating_sharks.append(parsed_shark)
            else:
                participating_sharks.append(take.shark_id)
        
        for pattern_name, shark_pair in self.collaboration_patterns.items():
            if all(shark in participating_sharks for shark in shark_pair):
                # Check if business aligns with this collaboration pattern
                if self._business_aligns_with_pattern(pitch_brief, pattern_name):
                    collaboration_signals.append({
                        "type": "complementary_expertise",
                        "sharks": shark_pair,
                        "context": f"Complementary expertise in {pattern_name}",
                        "likelihood": 0.6
                    })
        
        # Check for similar investment thesis
        shark_decisions = {}
        for take in cross_talk_takes:
            if isinstance(take, dict):
                provisional_decision = take.get('provisional_decision')
                shark_id = take.get('shark_id')
                if hasattr(shark_id, 'value'):
                    shark_id = shark_id
                else:
                    shark_id = self._parse_shark_id_from_string(str(shark_id))
            else:
                provisional_decision = getattr(take, 'provisional_decision', None)
                shark_id = take.shark_id
            
            if provisional_decision and shark_id:
                shark_decisions[shark_id] = provisional_decision
        
        # Find sharks with similar positive decisions
        positive_sharks = [
            shark for shark, decision in shark_decisions.items() 
            if decision == "lean_in"
        ]
        
        if len(positive_sharks) >= 2:
            collaboration_signals.append({
                "type": "aligned_thesis",
                "sharks": positive_sharks,
                "context": "Similar positive investment outlook",
                "likelihood": 0.5
            })
        
        return collaboration_signals
    
    def _business_aligns_with_pattern(self, pitch_brief: PitchBrief, pattern_name: str) -> bool:
        """Check if business aligns with collaboration pattern"""
        
        # Handle PitchBrief as dict or object
        if isinstance(pitch_brief, dict):
            business_text = str(pitch_brief.get('idea', '')).lower()
            category_raw = pitch_brief.get('category')
            category = getattr(category_raw, 'value', str(category_raw)).lower()
        else:
            business_text = getattr(pitch_brief, 'idea', '')
            business_text = business_text.lower() if isinstance(business_text, str) else ''
            category = getattr(getattr(pitch_brief, 'category', ''), 'value', str(getattr(pitch_brief, 'category', ''))).lower()
        
        pattern_alignments = {
            "brand_operations": ["d2c", "consumer", "retail", "brand", "marketing"],
            "health_consumer": ["health", "wellness", "beauty", "consumer", "d2c"],
            "platform_operations": ["saas", "marketplace", "platform", "b2b", "scaling"],
            "marketing_fintech": ["fintech", "payments", "financial", "d2c", "consumer"]
        }
        
        keywords = pattern_alignments.get(pattern_name, [])
        return any(keyword in business_text or keyword == category for keyword in keywords)
    
    def _extract_key_debates(
        self, 
        exchanges: List[CrossTalkExchange], 
        disagreements: List[str]
    ) -> List[str]:
        """Extract the main debate topics from exchanges"""
        
        debates = []
        
        # Extract topics from disagreement exchanges
        for exchange in exchanges:
            if exchange.exchange_type == "disagreement":
                # Simplify the content to extract the core debate topic
                topic = self._extract_debate_topic(exchange.content)
                if topic:
                    debates.append(topic)
        
        # Add general disagreement topics
        debates.extend(disagreements)
        
        # Remove duplicates and limit
        unique_debates = []
        seen_topics = set()
        
        for debate in debates:
            # Normalize topic for comparison
            normalized = debate.lower().strip()
            if normalized not in seen_topics:
                seen_topics.add(normalized)
                unique_debates.append(debate)
        
        return unique_debates[:5]  # Limit to top 5 debates
    
    def _extract_debate_topic(self, content: str) -> Optional[str]:
        """Extract the core topic from a debate statement"""
        
        # Common debate topics and their keywords
        topic_keywords = {
            "Market size and opportunity": ["market", "opportunity", "tam", "demand"],
            "Unit economics viability": ["economics", "margin", "cac", "ltv", "profitability"],
            "Scalability challenges": ["scale", "scaling", "growth", "operational"],
            "Competitive positioning": ["competition", "competitive", "differentiation"],
            "Execution capability": ["execution", "team", "capability", "experience"],
            "Technology approach": ["technology", "tech", "platform", "system"],
            "Regulatory risks": ["regulatory", "compliance", "legal", "approval"]
        }
        
        content_lower = content.lower()
        
        for topic, keywords in topic_keywords.items():
            if any(keyword in content_lower for keyword in keywords):
                return topic
        
        # If no specific topic identified, return a generic description
        if len(content) > 50:
            return "Business model approach"
        
        return None
    
    def _parse_shark_id_from_string(self, shark_str: str) -> Optional[SharkId]:
        """Parse shark ID from string representation"""
        if not shark_str:
            return None
        
        shark_str_lower = shark_str.lower()
        for shark_id in SharkId:
            if shark_id.value.lower() in shark_str_lower:
                return shark_id
        
        return None

__all__ = ["CrossTalkNode"]
