"""
Main orchestrator for AI Shark Tank evaluation pipeline.
Coordinates all nodes in the correct sequence using a state-based approach.
"""

import logging
import time
from typing import Dict, Any, List, Optional
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed

from .schemas import (
    PipelineState, RoundType, SharkId, Mode, create_empty_pipeline_state,
    SharkTake, RoundState
)
from .nodes import (
    PitchCanonicalizerNode, SharkEvaluationNode, InterrogationNode,
    CrossTalkNode, OfferNode, DealSynthesisNode, TranscriptCompilerNode
)
from .scoring import get_scoring_engine

logger = logging.getLogger(__name__)

class SharkTankOrchestrator:
    """
    Main orchestrator that coordinates the entire AI Shark Tank evaluation pipeline.
    
    Implements the LangGraph-style pipeline described in PRD Section 13.
    """
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        
        # Initialize nodes
        self.pitch_canonicalizer = PitchCanonicalizerNode()
        self.shark_nodes = {
            shark_id: SharkEvaluationNode(shark_id) 
            for shark_id in SharkId
        }
        self.interrogation_node = InterrogationNode()
        self.cross_talk_node = CrossTalkNode()
        self.offer_nodes = {
            shark_id: OfferNode(shark_id)
            for shark_id in SharkId
        }
        self.deal_synthesis_node = DealSynthesisNode()
        self.transcript_compiler = TranscriptCompilerNode()
        self.scoring_engine = get_scoring_engine()
        
        # Configuration
        self.max_parallel_sharks = self.config.get("max_parallel_sharks", 6)
        self.enable_cross_talk = self.config.get("enable_cross_talk", True)
        self.enable_joint_offers = self.config.get("enable_joint_offers", True)
        self.timeout_per_round = self.config.get("timeout_per_round", 60)  # seconds
    
    def run_pitch_pipeline(
        self,
        pitch_text: str,
        structured_fields: Optional[Dict[str, Any]] = None,
        mode: Mode = Mode.SERIOUS,
        participating_sharks: Optional[List[SharkId]] = None
    ) -> PipelineState:
        """
        Run the complete pitch evaluation pipeline.
        
        Args:
            pitch_text: Raw pitch description
            structured_fields: Optional structured form data
            mode: Evaluation mode (serious/roast)
            participating_sharks: Which sharks to include (all by default)
            
        Returns:
            Complete pipeline state with all results
        """
        
        # Initialize pipeline state
        state = create_empty_pipeline_state(pitch_text, mode)
        state.structured_input = structured_fields or {}
        state.start_time = time.time()
        
        # Set participating sharks
        if participating_sharks is None:
            participating_sharks = list(SharkId)
        
        try:
            logger.info(f"Starting pitch evaluation pipeline in {mode.value} mode")
            
            # Step 1: Canonicalize pitch
            state = self._execute_pitch_canonicalization(state)
            
            # Step 2: Initial shark reactions (parallel)
            state = self._execute_shark_round(
                state, RoundType.INITIAL, participating_sharks
            )
            
            # Step 3: Interrogation round
            state = self._execute_interrogation_round(state, participating_sharks)
            
            # Step 4: Cross-talk round (if enabled)
            if self.enable_cross_talk:
                state = self._execute_cross_talk_round(state, participating_sharks)
            
            # Step 5: Offer generation (parallel)
            state = self._execute_offer_round(state, participating_sharks)
            
            # Step 6: Deal synthesis
            state = self._execute_deal_synthesis(state)
            
            # Step 7: Scoring
            state = self._execute_scoring(state)
            
            # Step 8: Transcript compilation
            state = self._execute_transcript_compilation(state)
            
            # Finalize
            state.end_time = time.time()
            
            logger.info(f"Pipeline completed successfully in {state.end_time - state.start_time:.2f}s")
            
            return state
            
        except Exception as e:
            error_msg = f"Pipeline execution failed: {str(e)}"
            logger.error(error_msg)
            
            state.errors.append(error_msg)
            state.end_time = time.time()
            
            # Try to generate partial results
            self._generate_partial_results(state)
            
            return state
    
    def _execute_pitch_canonicalization(self, state: PipelineState) -> PipelineState:
        """Execute pitch canonicalization step"""
        
        logger.info("Executing pitch canonicalization")
        
        try:
            # Convert state to dict for node processing
            state_dict = state.model_dump()
            
            # Process canonicalization
            result_dict = self.pitch_canonicalizer.process(state_dict)
            
            # Update state
            if "pitch_brief" in result_dict:
                state.pitch_brief = result_dict["pitch_brief"]
            
            if "errors" in result_dict:
                state.errors.extend(result_dict["errors"])
            
            # Mark canonicalization round as complete
            canon_round = state.rounds.get(RoundType.CANONICALIZATION)
            if canon_round:
                canon_round.completed = True
            
            logger.info("Pitch canonicalization completed")
            
        except Exception as e:
            error_msg = f"Pitch canonicalization failed: {str(e)}"
            logger.error(error_msg)
            state.errors.append(error_msg)
        
        return state
    
    def _execute_shark_round(
        self, 
        state: PipelineState, 
        round_type: RoundType,
        participating_sharks: List[SharkId]
    ) -> PipelineState:
        """Execute a round of shark evaluations in parallel"""
        
        logger.info(f"Executing {round_type.value} round with {len(participating_sharks)} sharks")
        
        # Prepare round state
        round_state = RoundState(
            round_type=round_type,
            participating_sharks=participating_sharks,
            shark_takes={},
            completed=False
        )
        
        try:
            # Execute sharks in parallel
            shark_takes = self._execute_sharks_parallel(
                state, round_type, participating_sharks
            )
            
            # Update round state
            round_state.shark_takes = {
                take.shark_id: take for take in shark_takes
            }
            round_state.completed = True
            
            # Update pipeline state
            state.rounds[round_type] = round_state
            
            logger.info(f"{round_type.value} round completed with {len(shark_takes)} responses")
            
        except Exception as e:
            error_msg = f"{round_type.value} round failed: {str(e)}"
            logger.error(error_msg)
            state.errors.append(error_msg)
            
            # Mark round as failed but continue
            round_state.completed = False
            state.rounds[round_type] = round_state
        
        return state
    
    def _execute_sharks_parallel(
        self,
        state: PipelineState,
        round_type: RoundType,
        participating_sharks: List[SharkId]
    ) -> List[SharkTake]:
        """Execute shark evaluations in parallel"""
        
        shark_takes = []
        state_dict = state.model_dump()
        
        # Use ThreadPoolExecutor for parallel execution
        with ThreadPoolExecutor(max_workers=self.max_parallel_sharks) as executor:
            
            # Submit shark evaluation tasks
            future_to_shark = {
                executor.submit(
                    self._execute_single_shark, 
                    shark_id, 
                    state_dict, 
                    round_type
                ): shark_id
                for shark_id in participating_sharks
            }
            
            # Collect results with timeout
            for future in as_completed(future_to_shark, timeout=self.timeout_per_round):
                shark_id = future_to_shark[future]
                
                try:
                    shark_take = future.result(timeout=30)  # 30s per shark
                    shark_takes.append(shark_take)
                    
                except Exception as e:
                    logger.error(f"Shark {shark_id.value} evaluation failed: {e}")
                    # Create fallback response
                    fallback_take = SharkTake(
                        shark_id=shark_id,
                        round_type=round_type,
                        tone=state.mode,
                        initial_reaction=f"Technical evaluation error for {shark_id.value}",
                        provisional_decision="neutral"
                    )
                    shark_takes.append(fallback_take)
        
        return shark_takes
    
    def _execute_single_shark(
        self, 
        shark_id: SharkId, 
        state_dict: Dict[str, Any], 
        round_type: RoundType
    ) -> SharkTake:
        """Execute evaluation for a single shark"""
        
        shark_node = self.shark_nodes[shark_id]
        return shark_node.process(state_dict, round_type)
    
    def _execute_interrogation_round(
        self, 
        state: PipelineState, 
        participating_sharks: List[SharkId]
    ) -> PipelineState:
        """Execute interrogation round processing"""
        
        logger.info("Executing interrogation round processing")
        
        try:
            # First run the shark interrogation responses
            state = self._execute_shark_round(
                state, RoundType.INTERROGATION, participating_sharks
            )
            
            # Then process the interrogation summary
            state_dict = state.model_dump()
            result_dict = self.interrogation_node.process(state_dict)
            
            # Update state
            if "interrogation_summary" in result_dict:
                state.interrogation_summary = result_dict["interrogation_summary"]
            
            if "errors" in result_dict:
                state.errors.extend(result_dict["errors"])
            
            logger.info("Interrogation round processing completed")
            
        except Exception as e:
            error_msg = f"Interrogation round processing failed: {str(e)}"
            logger.error(error_msg)
            state.errors.append(error_msg)
        
        return state
    
    def _execute_cross_talk_round(
        self, 
        state: PipelineState, 
        participating_sharks: List[SharkId]
    ) -> PipelineState:
        """Execute cross-talk round processing"""
        
        logger.info("Executing cross-talk round processing")
        
        try:
            # First run the shark cross-talk responses
            state = self._execute_shark_round(
                state, RoundType.CROSS_TALK, participating_sharks
            )
            
            # Then process the cross-talk summary
            state_dict = state.model_dump()
            result_dict = self.cross_talk_node.process(state_dict)
            
            # Update state
            if "cross_talk_summary" in result_dict:
                state.cross_talk_summary = result_dict["cross_talk_summary"]
            
            if "errors" in result_dict:
                state.errors.extend(result_dict["errors"])
            
            logger.info("Cross-talk round processing completed")
            
        except Exception as e:
            error_msg = f"Cross-talk round processing failed: {str(e)}"
            logger.error(error_msg)
            state.errors.append(error_msg)
        
        return state
    
    def _execute_offer_round(
        self, 
        state: PipelineState, 
        participating_sharks: List[SharkId]
    ) -> PipelineState:
        """Execute offer generation round"""
        
        logger.info("Executing offer generation round")
        
        try:
            # Execute offer generation in parallel
            offers = self._execute_offers_parallel(state, participating_sharks)
            
            # Update state
            state.offers = offers
            
            # Create offer round state
            offer_round = RoundState(
                round_type=RoundType.OFFER,
                participating_sharks=participating_sharks,
                completed=True
            )
            state.rounds[RoundType.OFFER] = offer_round
            
            logger.info(f"Offer round completed with {len(offers)} offers")
            
        except Exception as e:
            error_msg = f"Offer round failed: {str(e)}"
            logger.error(error_msg)
            state.errors.append(error_msg)
        
        return state
    
    def _execute_offers_parallel(
        self, 
        state: PipelineState, 
        participating_sharks: List[SharkId]
    ) -> List:
        """Execute offer generation in parallel"""
        
        offers = []
        state_dict = state.model_dump()
        
        # Use ThreadPoolExecutor for parallel execution
        with ThreadPoolExecutor(max_workers=self.max_parallel_sharks) as executor:
            
            # Submit offer generation tasks
            future_to_shark = {
                executor.submit(
                    self._execute_single_offer, 
                    shark_id, 
                    state_dict
                ): shark_id
                for shark_id in participating_sharks
            }
            
            # Collect results
            for future in as_completed(future_to_shark, timeout=self.timeout_per_round):
                shark_id = future_to_shark[future]
                
                try:
                    offer = future.result(timeout=30)
                    offers.append(offer)
                    
                except Exception as e:
                    logger.error(f"Offer generation failed for {shark_id.value}: {e}")
                    # Create fallback offer (OUT decision)
                    from .schemas import Offer, InvestmentDecision
                    fallback_offer = Offer(
                        shark_id=shark_id,
                        decision=InvestmentDecision.OUT,
                        reasoning=f"Technical error in offer generation"
                    )
                    offers.append(fallback_offer)
        
        return offers
    
    def _execute_single_offer(self, shark_id: SharkId, state_dict: Dict[str, Any]):
        """Execute offer generation for a single shark"""
        
        offer_node = self.offer_nodes[shark_id]
        return offer_node.process(state_dict)
    
    def _execute_deal_synthesis(self, state: PipelineState) -> PipelineState:
        """Execute deal synthesis step"""
        
        logger.info("Executing deal synthesis")
        
        try:
            state_dict = state.model_dump()
            result_dict = self.deal_synthesis_node.process(state_dict)
            
            # Update state
            if "deal_summary" in result_dict:
                state.deal_summary = result_dict["deal_summary"]
            
            if "errors" in result_dict:
                state.errors.extend(result_dict["errors"])
            
            logger.info("Deal synthesis completed")
            
        except Exception as e:
            error_msg = f"Deal synthesis failed: {str(e)}"
            logger.error(error_msg)
            state.errors.append(error_msg)
        
        return state
    
    def _execute_scoring(self, state: PipelineState) -> PipelineState:
        """Execute scoring step"""
        
        logger.info("Executing scoring")
        
        try:
            if not state.pitch_brief:
                raise ValueError("No pitch brief available for scoring")
            
            # Collect all shark takes
            all_shark_takes = []
            for round_state in state.rounds.values():
                all_shark_takes.extend(list(round_state.shark_takes.values()))
            
            # Calculate scores
            scores = self.scoring_engine.calculate_scores(
                state.pitch_brief,
                all_shark_takes,
                state.offers
            )
            
            state.scores = scores
            
            logger.info("Scoring completed")
            
        except Exception as e:
            error_msg = f"Scoring failed: {str(e)}"
            logger.error(error_msg)
            state.errors.append(error_msg)
        
        return state
    
    def _execute_transcript_compilation(self, state: PipelineState) -> PipelineState:
        """Execute transcript compilation step"""
        
        logger.info("Executing transcript compilation")
        
        try:
            state_dict = state.model_dump()
            result_dict = self.transcript_compiler.process(state_dict)
            
            # Update state
            if "transcript" in result_dict:
                state.transcript = result_dict["transcript"]
            
            if "errors" in result_dict:
                state.errors.extend(result_dict["errors"])
            
            logger.info("Transcript compilation completed")
            
        except Exception as e:
            error_msg = f"Transcript compilation failed: {str(e)}"
            logger.error(error_msg)
            state.errors.append(error_msg)
        
        return state
    
    def _generate_partial_results(self, state: PipelineState) -> None:
        """Generate partial results when pipeline fails"""
        
        logger.info("Generating partial results due to pipeline failure")
        
        try:
            # Try to create basic transcript if missing
            if not state.transcript:
                from .schemas import Transcript, TranscriptEntry
                state.transcript = Transcript(
                    entries=[
                        TranscriptEntry(
                            speaker="System",
                            round_type=RoundType.CANONICALIZATION,
                            content="Evaluation incomplete due to technical issues",
                            timestamp=time.time(),
                            metadata={"type": "error"}
                        )
                    ],
                    summary="Partial evaluation completed",
                    key_moments=["Technical issues encountered"],
                    total_duration=0.0
                )
            
            # Try basic scoring if missing
            if not state.scores and state.pitch_brief:
                from .schemas import Scores
                state.scores = Scores(
                    scalability=5,
                    profitability=5,
                    market_fit=5,
                    brand_potential=5,
                    overall_score=5.0,
                    confidence=0.3,
                    reasons=["Partial evaluation due to technical issues"]
                )
            
        except Exception as e:
            logger.error(f"Failed to generate partial results: {e}")

# Global orchestrator instance
_orchestrator: Optional[SharkTankOrchestrator] = None

def get_orchestrator(config: Optional[Dict[str, Any]] = None) -> SharkTankOrchestrator:
    """Get or create global orchestrator instance"""
    global _orchestrator
    if _orchestrator is None:
        _orchestrator = SharkTankOrchestrator(config)
    return _orchestrator

# Convenience function for direct pipeline execution
def run_pitch_pipeline(
    pitch_text: str,
    structured_fields: Optional[Dict[str, Any]] = None,
    mode: str = "serious",
    use_mock: bool = False,
    **kwargs
) -> Dict[str, Any]:
    """
    Run pitch pipeline and return results as dictionary.
    
    This is the main entry point used by the UI.
    """
    
    # Handle mock mode by setting environment variable for this session
    import os
    original_mock_mode = os.environ.get("FORCE_MOCK_MODE")
    if use_mock:
        os.environ["FORCE_MOCK_MODE"] = "true"
    
    try:
        orchestrator = get_orchestrator()
        
        # Convert mode string to enum
        mode_enum = Mode.SERIOUS if mode.lower() == "serious" else Mode.ROAST
        
        # Run pipeline (orchestrator method doesn't need use_mock parameter)
        result_state = orchestrator.run_pitch_pipeline(
            pitch_text=pitch_text,
            structured_fields=structured_fields,
            mode=mode_enum
        )
    finally:
        # Restore original environment
        if original_mock_mode is not None:
            os.environ["FORCE_MOCK_MODE"] = original_mock_mode
        elif "FORCE_MOCK_MODE" in os.environ:
            del os.environ["FORCE_MOCK_MODE"]
    
    # Convert to dictionary for UI consumption
    return {
        "pitch_brief": result_state.pitch_brief.model_dump() if result_state.pitch_brief else None,
        "transcript": result_state.transcript.model_dump() if result_state.transcript else None,
        "offers": [offer.model_dump() if hasattr(offer, 'model_dump') else offer for offer in result_state.offers],
        "deal_summary": result_state.deal_summary.model_dump() if result_state.deal_summary else None,
        "scores": result_state.scores.model_dump() if result_state.scores else None,
        "errors": result_state.errors,
        "total_duration": (result_state.end_time or 0) - (result_state.start_time or 0),
        "success": len(result_state.errors) == 0
    }

__all__ = [
    "SharkTankOrchestrator", 
    "get_orchestrator", 
    "run_pitch_pipeline"
]
