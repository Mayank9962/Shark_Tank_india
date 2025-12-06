"""
Transcript compiler node that creates readable conversation transcript.
Final processing step that compiles all rounds into a coherent narrative.
"""

import logging
from typing import Dict, Any, List
from datetime import datetime

from ..schemas import (
    TranscriptEntry, Transcript, RoundType, SharkId, SharkTake, 
    Offer, DealSummary, Mode
)

logger = logging.getLogger(__name__)

class TranscriptCompilerNode:
    """
    Node that compiles all rounds into a readable conversation transcript.
    
    Creates a narrative flow that captures:
    - Round progression
    - Shark personalities and interactions
    - Key decision points
    - Final outcomes
    """
    
    def __init__(self):
        self.shark_display_names = {
            SharkId.AMAN: "Aman Gupta",
            SharkId.PEYUSH: "Peyush Bansal", 
            SharkId.NAMITA: "Namita Thapar",
            SharkId.VINEETA: "Vineeta Singh",
            SharkId.ANUPAM: "Anupam Mittal",
            SharkId.ASHNEER: "Ashneer Grover"
        }
    
    def process(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """
        Compile complete transcript from all rounds.
        
        Args:
            state: Complete pipeline state with all rounds
            
        Returns:
            Updated state with compiled transcript
        """
        try:
            # Create transcript entries from all rounds
            entries = []
            start_time = state.get("start_time", datetime.now().timestamp())
            
            # Add pitch introduction
            entries.append(self._create_pitch_intro_entry(state, start_time))
            
            # Process each round
            round_order = [
                RoundType.INITIAL,
                RoundType.INTERROGATION, 
                RoundType.CROSS_TALK,
                RoundType.OFFER
            ]
            
            for round_type in round_order:
                round_entries = self._compile_round_entries(state, round_type, start_time)
                entries.extend(round_entries)
            
            # Add deal summary
            entries.append(self._create_deal_summary_entry(state, start_time))
            
            # Generate summary and key moments
            summary = self._generate_transcript_summary(state)
            key_moments = self._extract_key_moments(entries, state)
            
            # Calculate total duration
            total_duration = (datetime.now().timestamp() - start_time) if start_time else 0
            
            # Create transcript object
            transcript = Transcript(
                entries=entries,
                summary=summary,
                key_moments=key_moments,
                total_duration=total_duration
            )
            
            # Update state
            state["transcript"] = transcript
            
            logger.info(f"Transcript compiled with {len(entries)} entries")
            
            return state
            
        except Exception as e:
            error_msg = f"Transcript compilation failed: {str(e)}"
            logger.error(error_msg)
            state["errors"] = state.get("errors", []) + [error_msg]
            
            # Create minimal fallback transcript
            state["transcript"] = self._create_fallback_transcript(state)
            return state
    
    def _create_pitch_intro_entry(self, state: Dict[str, Any], start_time: float) -> TranscriptEntry:
        """Create introduction entry for the pitch"""
        
        pitch_brief = state.get("pitch_brief")
        mode = state.get("mode", Mode.SERIOUS)
        
        if pitch_brief:
            # Handle both dict and object formats
            if isinstance(pitch_brief, dict):
                idea = pitch_brief.get('idea', 'business idea')
                ask_amount = pitch_brief.get('ask_amount')
                ask_equity = pitch_brief.get('ask_equity')
            else:
                idea = getattr(pitch_brief, 'idea', 'business idea')
                ask_amount = getattr(pitch_brief, 'ask_amount', None)
                ask_equity = getattr(pitch_brief, 'ask_equity', None)
            
            content = f"Founder pitches: {idea[:200]}..."
            if ask_amount and ask_equity:
                content += f" Seeking ₹{ask_amount:,.0f} for {ask_equity}% equity."
        else:
            content = "Founder presents their business idea to the sharks."
        
        mode_note = " [Roast Mode]" if mode == Mode.ROAST else ""
        content += mode_note
        
        return TranscriptEntry(
            speaker="Founder",
            round_type=RoundType.CANONICALIZATION,
            content=content,
            timestamp=start_time,
            metadata={"type": "intro", "mode": mode.value}
        )
    
    def _compile_round_entries(
        self, 
        state: Dict[str, Any], 
        round_type: RoundType, 
        start_time: float
    ) -> List[TranscriptEntry]:
        """Compile entries for a specific round"""
        
        entries = []
        
        # Add round header
        entries.append(self._create_round_header_entry(round_type, start_time))
        
        # Get shark takes for this round
        rounds_data = state.get("rounds", {})
        round_data = rounds_data.get(round_type, {})
        shark_takes = round_data.get("shark_takes", {})
        
        # Sort sharks for consistent ordering
        sorted_sharks = sorted(shark_takes.keys(), key=lambda x: x.value)
        
        # Add shark responses
        for shark_id in sorted_sharks:
            shark_take = shark_takes[shark_id]
            entry = self._create_shark_response_entry(shark_take, start_time)
            entries.append(entry)
        
        # Add round summary if available
        round_summary = self._get_round_summary(state, round_type)
        if round_summary:
            entries.append(self._create_round_summary_entry(
                round_type, round_summary, start_time
            ))
        
        return entries
    
    def _create_round_header_entry(self, round_type: RoundType, start_time: float) -> TranscriptEntry:
        """Create header entry for round"""
        
        round_descriptions = {
            RoundType.INITIAL: "Round 1: Initial Reactions",
            RoundType.INTERROGATION: "Round 2: Deep Dive Questions", 
            RoundType.CROSS_TALK: "Round 3: Shark Discussions",
            RoundType.OFFER: "Round 4: Investment Decisions"
        }
        
        content = f"\n--- {round_descriptions.get(round_type, round_type.value.title())} ---\n"
        
        return TranscriptEntry(
            speaker="System",
            round_type=round_type,
            content=content,
            timestamp=start_time + 1,  # Slight offset
            metadata={"type": "round_header"}
        )
    
    def _create_shark_response_entry(self, shark_take: SharkTake | dict, start_time: float) -> TranscriptEntry:
        """Create entry for individual shark response"""
        
        # Handle both dict and object formats for display name
        if isinstance(shark_take, dict):
            shark_id_raw = shark_take.get('shark_id')
            shark_id_enum = shark_id_raw if hasattr(shark_id_raw, 'value') else None
            if shark_id_enum is None and isinstance(shark_id_raw, str):
                try:
                    shark_id_enum = SharkId(shark_id_raw)
                except Exception:
                    shark_id_enum = None
            shark_name = self.shark_display_names.get(shark_id_enum, str(getattr(shark_id_raw, 'value', shark_id_raw)))
        else:
            shark_name = self.shark_display_names.get(shark_take.shark_id, shark_take.shark_id.value)
        
        # Build content based on round type
        content_parts = []
        
        if isinstance(shark_take, dict):
            initial_reaction = shark_take.get('initial_reaction')
        else:
            initial_reaction = shark_take.initial_reaction
        if initial_reaction:
            content_parts.append(initial_reaction)
        
        # Add round-specific content
        round_type_val = shark_take.get('round_type') if isinstance(shark_take, dict) else shark_take.round_type
        if round_type_val == RoundType.INITIAL or getattr(round_type_val, 'value', None) == 'initial':
            if isinstance(shark_take, dict):
                key_opportunities = shark_take.get('key_opportunities', []) or []
                key_risks = shark_take.get('key_risks', []) or []
            else:
                key_opportunities = getattr(shark_take, 'key_opportunities', []) or []
                key_risks = getattr(shark_take, 'key_risks', []) or []
            if key_opportunities:
                content_parts.append(f"Opportunities: {', '.join(key_opportunities[:2])}")
            if key_risks:
                content_parts.append(f"Risks: {', '.join(key_risks[:2])}")
        
        elif round_type_val == RoundType.INTERROGATION or getattr(round_type_val, 'value', None) == 'interrogation':
            if isinstance(shark_take, dict):
                probing_questions = shark_take.get('probing_questions', []) or []
                assumptions_list = shark_take.get('assumptions', []) or []
            else:
                probing_questions = getattr(shark_take, 'probing_questions', []) or []
                assumptions_list = getattr(shark_take, 'assumptions', []) or []
            if probing_questions:
                questions = " ".join(probing_questions[:3])
                content_parts.append(f"Questions: {questions}")
            if assumptions_list:
                content_parts.append(f"Assumptions: {assumptions_list[0]}")
        
        elif round_type_val == RoundType.CROSS_TALK or getattr(round_type_val, 'value', None) == 'cross_talk':
            if isinstance(shark_take, dict):
                refs = shark_take.get('cross_talk_references', []) or []
            else:
                refs = getattr(shark_take, 'cross_talk_references', []) or []
            if refs:
                ref_text = " ".join(refs[:2])
                content_parts.append(f"Response to others: {ref_text}")
        
        content = " | ".join(content_parts) if content_parts else "Evaluating the opportunity..."
        
        # Add metadata (handle both dict and object formats)
        if isinstance(shark_take, dict):
            shark_id_raw = shark_take.get('shark_id', 'unknown')
            round_type_raw = shark_take.get('round_type', 'unknown')
            confidence = shark_take.get('confidence_level')
            provisional_decision = shark_take.get('provisional_decision')
            
            # Handle shark_id conversion
            if hasattr(shark_id_raw, 'value'):
                shark_id = shark_id_raw.value
            else:
                shark_id = str(shark_id_raw)
            
            # Handle round_type conversion
            if hasattr(round_type_raw, 'value'):
                round_type = round_type_raw.value
            else:
                round_type = str(round_type_raw)
        else:
            shark_id = getattr(shark_take.shark_id, 'value', 'unknown')
            round_type = getattr(shark_take.round_type, 'value', 'unknown')
            confidence = getattr(shark_take, 'confidence_level', None)
            provisional_decision = getattr(shark_take, 'provisional_decision', None)
        
        metadata = {
            "shark_id": shark_id,
            "round_type": round_type,
            "confidence": confidence,
            "provisional_decision": provisional_decision
        }
        
        # Determine round_type for the entry
        entry_round_type = round_type_val if isinstance(round_type_val, RoundType) else RoundType(round_type) if isinstance(round_type_val, str) else RoundType.INITIAL
        
        return TranscriptEntry(
            speaker=shark_name,
            round_type=entry_round_type,
            content=content,
            timestamp=start_time + 2,  # Offset for ordering
            metadata=metadata
        )
    
    def _get_round_summary(self, state: Dict[str, Any], round_type: RoundType) -> str:
        """Get summary for specific round"""
        
        if round_type == RoundType.INTERROGATION:
            interrogation_summary = state.get("interrogation_summary")
            if interrogation_summary:
                if isinstance(interrogation_summary, dict):
                    merged_questions = interrogation_summary.get('merged_questions', [])
                else:
                    merged_questions = getattr(interrogation_summary, 'merged_questions', [])
                return f"Key questions raised: {len(merged_questions)} areas explored"
        
        elif round_type == RoundType.CROSS_TALK:
            cross_talk_summary = state.get("cross_talk_summary")
            if cross_talk_summary:
                if isinstance(cross_talk_summary, dict):
                    agreements = len(cross_talk_summary.get('agreements', []))
                    disagreements = len(cross_talk_summary.get('disagreements', []))
                else:
                    agreements = len(getattr(cross_talk_summary, 'agreements', []))
                    disagreements = len(getattr(cross_talk_summary, 'disagreements', []))
                return f"Cross-talk resulted in {agreements} agreements and {disagreements} debates"
        
        elif round_type == RoundType.OFFER:
            offers = state.get("offers", [])
            investing_count = 0
            for o in offers:
                if isinstance(o, dict):
                    decision = o.get('decision')
                    decision_value = getattr(decision, 'value', str(decision)) if decision else 'out'
                else:
                    decision_value = getattr(o.decision, 'value', 'out')
                if decision_value == "invest":
                    investing_count += 1
            return f"Investment decisions: {investing_count} sharks investing"
        
        return ""
    
    def _create_round_summary_entry(
        self, 
        round_type: RoundType, 
        summary: str, 
        start_time: float
    ) -> TranscriptEntry:
        """Create summary entry for round"""
        
        return TranscriptEntry(
            speaker="System",
            round_type=round_type,
            content=f"Summary: {summary}",
            timestamp=start_time + 3,
            metadata={"type": "round_summary"}
        )
    
    def _create_deal_summary_entry(self, state: Dict[str, Any], start_time: float) -> TranscriptEntry:
        """Create final deal summary entry"""
        
        deal_summary = state.get("deal_summary")
        offers = state.get("offers", [])
        
        if not deal_summary:
            content = "Deal outcome analysis pending..."
            deal_type = "unknown"
        else:
            # Normalize deal_summary whether dict or object
            if isinstance(deal_summary, dict):
                deal_type = deal_summary.get("deal_type")
                participating_sharks = deal_summary.get("participating_sharks", [])
                total_amount_inr = deal_summary.get("total_amount_inr", 0)
                total_equity_percentage = deal_summary.get("total_equity_percentage", 0)
                implied_valuation = deal_summary.get("implied_valuation", 0)
                rationale = deal_summary.get("rationale", "")
                recommendations = deal_summary.get("recommendations", [])
            else:
                deal_type = getattr(deal_summary, "deal_type", None)
                participating_sharks = getattr(deal_summary, "participating_sharks", [])
                total_amount_inr = getattr(deal_summary, "total_amount_inr", 0)
                total_equity_percentage = getattr(deal_summary, "total_equity_percentage", 0)
                implied_valuation = getattr(deal_summary, "implied_valuation", 0)
                rationale = getattr(deal_summary, "rationale", "")
                recommendations = getattr(deal_summary, "recommendations", [])
            
            title = (deal_type or "unknown").upper()
            content_parts = [f"\n--- FINAL OUTCOME: {title} ---"]
            
            if deal_type == "solo" and participating_sharks:
                shark_name = self.shark_display_names.get(participating_sharks[0])
                content_parts.append(
                    f"{shark_name} invests ₹{total_amount_inr:,.0f} "
                    f"for {total_equity_percentage}% equity "
                    f"(₹{implied_valuation:,.0f} valuation)"
                )
            
            elif deal_type == "joint" and participating_sharks:
                shark_names = [
                    self.shark_display_names.get(shark, getattr(shark, 'value', str(shark)))
                    for shark in participating_sharks
                ]
                content_parts.append(
                    f"Joint investment by {' & '.join(shark_names)}: "
                    f"₹{total_amount_inr:,.0f} for {total_equity_percentage}% equity"
                )
            
            elif deal_type == "no_deal":
                investing_offers = []
                for o in offers:
                    if isinstance(o, dict):
                        decision = o.get('decision')
                        decision_value = getattr(decision, 'value', str(decision)) if decision else 'out'
                    else:
                        decision_value = getattr(o.decision, 'value', 'out')
                    if decision_value == "invest":
                        investing_offers.append(o)
                if investing_offers:
                    content_parts.append("Multiple offers available - founder to decide")
                else:
                    content_parts.append("No investment offers - sharks passed on the opportunity")
            
            if rationale:
                content_parts.append(f"Rationale: {rationale}")
            
            if recommendations:
                content_parts.append(f"Recommendations: {'; '.join(recommendations[:3])}")
            
            content = "\n".join(content_parts)
        
        return TranscriptEntry(
            speaker="System",
            round_type=RoundType.SYNTHESIS,
            content=content,
            timestamp=start_time + 10,
            metadata={"type": "final_outcome", "deal_type": deal_type}
        )
    
    def _generate_transcript_summary(self, state: Dict[str, Any]) -> str:
        """Generate overall transcript summary"""
        
        pitch_brief = state.get("pitch_brief")
        deal_summary = state.get("deal_summary")
        offers = state.get("offers", [])
        
        summary_parts = []
        
        # Business summary
        if pitch_brief:
            if isinstance(pitch_brief, dict):
                category = pitch_brief.get('category')
                geography = pitch_brief.get('geography', 'India')
                category_value = getattr(category, 'value', str(category)).title() if category else 'Business'
            else:
                category_value = getattr(pitch_brief.category, 'value', 'Business').title()
                geography = getattr(pitch_brief, 'geography', 'India')
            summary_parts.append(f"{category_value} business in {geography}")
        
        # Shark participation
        participating_sharks = set()
        rounds_data = state.get("rounds", {})
        for round_data in rounds_data.values():
            shark_takes = round_data.get("shark_takes", {})
            participating_sharks.update(shark_takes.keys())
        summary_parts.append(f"{len(participating_sharks)} sharks participated")
        
        # Investment outcome
        investing_count = 0
        for o in offers:
            if isinstance(o, dict):
                decision = o.get('decision')
                decision_value = getattr(decision, 'value', str(decision)) if decision else 'out'
            else:
                decision_value = getattr(o.decision, 'value', 'out')
            if decision_value == "invest":
                investing_count += 1
        if investing_count > 0:
            summary_parts.append(f"{investing_count} investment offers received")
        else:
            summary_parts.append("No investment offers")
        
        # Final deal
        if deal_summary:
            if isinstance(deal_summary, dict):
                deal_type = deal_summary.get('deal_type')
            else:
                deal_type = getattr(deal_summary, 'deal_type', None)
            if deal_type == "solo":
                summary_parts.append("Solo deal recommended")
            elif deal_type == "joint":
                summary_parts.append("Joint investment opportunity")
            else:
                summary_parts.append("No deal concluded")
        
        return ". ".join(summary_parts) + "."
    
    def _extract_key_moments(self, entries: List[TranscriptEntry], state: Dict[str, Any]) -> List[str]:
        """Extract key moments from the transcript"""
        
        key_moments = []
        
        # Investment decisions
        offers = state.get("offers", [])
        for offer in offers:
            if isinstance(offer, dict):
                decision = offer.get('decision')
                decision_value = getattr(decision, 'value', str(decision)) if decision else 'out'
                shark_id = offer.get('shark_id')
                amount_inr = offer.get('amount_inr', 0)
                equity_percentage = offer.get('equity_percentage', 0)
            else:
                decision_value = getattr(offer.decision, 'value', 'out')
                shark_id = offer.shark_id
                amount_inr = getattr(offer, 'amount_inr', 0)
                equity_percentage = getattr(offer, 'equity_percentage', 0)
            if decision_value == "invest":
                shark_name = self.shark_display_names.get(shark_id, str(shark_id))
                key_moments.append(
                    f"{shark_name} offers ₹{amount_inr:,.0f} for {equity_percentage}% equity"
                )
        
        # Major disagreements and collaborations
        cross_talk_summary = state.get("cross_talk_summary")
        if cross_talk_summary:
            if isinstance(cross_talk_summary, dict):
                key_debates = cross_talk_summary.get('key_debates', [])
                collaboration_signals = cross_talk_summary.get('collaboration_signals', [])
            else:
                key_debates = getattr(cross_talk_summary, 'key_debates', [])
                collaboration_signals = getattr(cross_talk_summary, 'collaboration_signals', [])
            if key_debates:
                for debate in key_debates[:2]:
                    key_moments.append(f"Debate: {debate}")
            if collaboration_signals:
                for signal in collaboration_signals[:1]:
                    if isinstance(signal, dict):
                        likelihood = signal.get("likelihood", 0)
                        sharks = signal.get("sharks", [])
                    else:
                        likelihood = getattr(signal, "likelihood", 0)
                        sharks = getattr(signal, "sharks", [])
                    if likelihood > 0.7 and len(sharks) >= 2:
                        shark_names = [self.shark_display_names.get(s, str(s)) for s in sharks[:2]]
                        key_moments.append(f"Collaboration opportunity: {' & '.join(shark_names)}")
        
        # Final deal
        deal_summary = state.get("deal_summary")
        if deal_summary:
            if isinstance(deal_summary, dict):
                deal_type = deal_summary.get('deal_type')
            else:
                deal_type = getattr(deal_summary, 'deal_type', None)
            if deal_type and deal_type != "no_deal":
                key_moments.append(f"Final outcome: {deal_type} deal")
        
        return key_moments[:5]
    
    def _create_fallback_transcript(self, state: Dict[str, Any]) -> Transcript:
        """Create minimal fallback transcript when compilation fails"""
        
        entries = [
            TranscriptEntry(
                speaker="System",
                round_type=RoundType.CANONICALIZATION,
                content="Transcript compilation encountered technical issues",
                timestamp=datetime.now().timestamp(),
                metadata={"type": "error"}
            )
        ]
        
        return Transcript(
            entries=entries,
            summary="Technical error prevented full transcript compilation",
            key_moments=["System error occurred"],
            total_duration=0.0
        )

__all__ = ["TranscriptCompilerNode"]
