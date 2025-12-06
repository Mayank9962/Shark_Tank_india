"""
Data schemas and models for AI Shark Tank system.
Defines all the structured data types used throughout the application.
"""

from __future__ import annotations
from typing import List, Dict, Optional, Any, Union, Literal
from pydantic import BaseModel, Field, validator
from enum import Enum
import json

# Enums for controlled vocabularies
class BusinessCategory(str, Enum):
    SAAS = "saas"
    MARKETPLACE = "marketplace"
    D2C = "d2c"
    HEALTH = "health"
    FINTECH = "fintech"
    FOOD = "food"
    MOBILITY = "mobility"
    OTHER = "other"

class CustomerType(str, Enum): 
    B2C = "b2c"
    B2B = "b2b"
    B2B2C = "b2b2c"
    MIXED = "mixed"
    UNKNOWN = "unknown"

class PricingModel(str, Enum):
    SUBSCRIPTION = "subscription"
    ONE_TIME = "one_time"
    HYBRID = "hybrid"
    FREEMIUM = "freemium"
    COMMISSION = "commission"
    UNKNOWN = "unknown"

class Mode(str, Enum):
    SERIOUS = "serious"
    ROAST = "roast"

class RoundType(str, Enum):
    CANONICALIZATION = "canonicalization"
    INITIAL = "initial"
    INTERROGATION = "interrogation"
    CROSS_TALK = "cross_talk"
    OFFER = "offer"
    SYNTHESIS = "synthesis"

class SharkId(str, Enum):
    AMAN = "aman"
    PEYUSH = "peyush"
    NAMITA = "namita"
    VINEETA = "vineeta"
    ANUPAM = "anupam"
    ASHNEER = "ashneer"

class InvestmentDecision(str, Enum):
    INVEST = "invest"
    OUT = "out"
    CONDITIONAL = "conditional"

# Core data models
class PricingInfo(BaseModel):
    """Pricing structure information"""
    currency: str = "INR"
    model: PricingModel = PricingModel.UNKNOWN
    price_point: Optional[float] = None
    description: Optional[str] = None

class CostStructure(BaseModel):
    """Cost structure breakdown"""
    cogs_percentage: Optional[float] = None
    fixed_costs: Optional[float] = None
    variable_costs: Optional[float] = None
    gross_margin: Optional[float] = None

class TractionMetrics(BaseModel):
    """Current business traction data"""
    users: Optional[int] = None
    revenue_monthly: Optional[float] = None
    revenue_annual: Optional[float] = None
    growth_rate_monthly: Optional[float] = None
    churn_rate: Optional[float] = None
    nps_score: Optional[float] = None

class PitchBrief(BaseModel):
    """Canonicalized pitch brief from user input"""
    idea: str = Field(..., description="Core business idea description")
    category: BusinessCategory = BusinessCategory.OTHER
    customer_type: CustomerType = CustomerType.UNKNOWN
    pricing: PricingInfo = Field(default_factory=PricingInfo)
    costs: CostStructure = Field(default_factory=CostStructure)
    acquisition_channels: List[str] = Field(default_factory=list)
    competitors: List[str] = Field(default_factory=list)
    geography: str = "Unknown"
    traction: TractionMetrics = Field(default_factory=TractionMetrics)
    constraints: List[str] = Field(default_factory=list)
    unknowns: List[str] = Field(default_factory=list)
    ask_amount: Optional[float] = None
    ask_equity: Optional[float] = None
    
    class Config:
        json_encoders = {
            BusinessCategory: lambda v: v.value,
            CustomerType: lambda v: v.value,
            PricingModel: lambda v: v.value
        }

class SharkTake(BaseModel):
    """Individual shark's evaluation and response"""
    shark_id: SharkId
    round_type: RoundType
    tone: Mode = Mode.SERIOUS
    
    # Content fields
    initial_reaction: Optional[str] = None
    key_risks: List[str] = Field(default_factory=list)
    key_opportunities: List[str] = Field(default_factory=list)
    probing_questions: List[str] = Field(default_factory=list)
    assumptions: List[str] = Field(default_factory=list)
    cross_talk_references: List[str] = Field(default_factory=list)
    
    # Decision fields
    provisional_decision: Optional[str] = None  # "lean_in", "neutral", "out"
    confidence_level: Optional[float] = None
    
    # Metadata
    response_time: float = 0.0
    token_usage: Dict[str, int] = Field(default_factory=dict)
    
    class Config:
        json_encoders = {
            SharkId: lambda v: v.value,
            RoundType: lambda v: v.value,
            Mode: lambda v: v.value
        }

class Offer(BaseModel):
    """Investment offer from a shark"""
    shark_id: SharkId
    decision: InvestmentDecision
    
    # Investment terms (if investing)
    amount_inr: Optional[float] = None
    equity_percentage: Optional[float] = None
    valuation_pre_money: Optional[float] = None
    valuation_post_money: Optional[float] = None
    
    # Explanation and conditions
    valuation_explanation: Optional[str] = None
    conditions: List[str] = Field(default_factory=list)
    reasoning: Optional[str] = None
    
    # Collaboration
    collaboration_refs: List[SharkId] = Field(default_factory=list)
    collaboration_likelihood: Optional[float] = None
    
    # Metadata
    confidence: Optional[float] = None
    
    @validator('equity_percentage')
    def validate_equity(cls, v):
        if v is not None and (v <= 0 or v > 100):
            raise ValueError('Equity percentage must be between 0 and 100')
        return v
    
    @validator('amount_inr')
    def validate_amount(cls, v):
        if v is not None and v <= 0:
            raise ValueError('Investment amount must be positive')
        return v

class JointOffer(BaseModel):
    """Combined offer from multiple sharks"""
    participating_sharks: List[SharkId]
    total_amount_inr: float
    total_equity_percentage: float
    individual_contributions: Dict[SharkId, Dict[str, float]]  # shark_id -> {amount, equity}
    combined_valuation: float
    rationale: str
    conditions: List[str] = Field(default_factory=list)
    synergies: List[str] = Field(default_factory=list)

class DealSummary(BaseModel):
    """Final deal outcome"""
    deal_type: Literal["solo", "joint", "no_deal"]
    participating_sharks: List[SharkId] = Field(default_factory=list)
    
    # Deal terms (if applicable)
    total_amount_inr: Optional[float] = None
    total_equity_percentage: Optional[float] = None
    implied_valuation: Optional[float] = None
    
    # Individual offers for reference
    individual_offers: List[Offer] = Field(default_factory=list)
    joint_offer: Optional[JointOffer] = None
    
    # Explanation
    rationale: str
    recommendations: List[str] = Field(default_factory=list)

class Scores(BaseModel):
    """Evaluation scores for the business idea"""
    scalability: int = Field(..., ge=1, le=10)
    profitability: int = Field(..., ge=1, le=10)
    market_fit: int = Field(..., ge=1, le=10)
    brand_potential: int = Field(..., ge=1, le=10)
    
    # Metadata
    overall_score: float = Field(..., ge=1.0, le=10.0)
    confidence: float = Field(..., ge=0.0, le=1.0)
    reasons: List[str] = Field(default_factory=list)
    
    # Individual shark impressions
    shark_impressions: Dict[SharkId, str] = Field(default_factory=dict)

class RoundState(BaseModel):
    """State for a specific round of evaluation"""
    round_type: RoundType
    participating_sharks: List[SharkId]
    shark_takes: Dict[SharkId, SharkTake] = Field(default_factory=dict)
    round_summary: Optional[str] = None
    completed: bool = False
    
class InterrogationSummary(BaseModel):
    """Summary of interrogation round"""
    merged_questions: List[str]
    missing_info_resolutions: Dict[str, str]
    assumptions_made: List[str]
    shark_focus_areas: Dict[SharkId, List[str]]

class CrossTalkExchange(BaseModel):
    """Individual cross-talk exchange between sharks"""
    initiating_shark: SharkId
    referenced_shark: SharkId
    exchange_type: Literal["agreement", "disagreement", "question", "collaboration"]
    content: str

class CrossTalkSummary(BaseModel):
    """Summary of cross-talk round"""
    exchanges: List[CrossTalkExchange]
    agreements: List[str]
    disagreements: List[str]
    collaboration_signals: List[Dict[str, Any]]
    key_debates: List[str]

class PipelineState(BaseModel):
    """Complete state of the pitch evaluation pipeline"""
    # Input
    original_pitch: str
    structured_input: Dict[str, Any] = Field(default_factory=dict)
    mode: Mode = Mode.SERIOUS
    
    # Processed data
    pitch_brief: Optional[PitchBrief] = None
    
    # Round states
    rounds: Dict[RoundType, RoundState] = Field(default_factory=dict)
    interrogation_summary: Optional[InterrogationSummary] = None
    cross_talk_summary: Optional[CrossTalkSummary] = None
    
    # Final outputs
    offers: List[Offer] = Field(default_factory=list)
    deal_summary: Optional[DealSummary] = None
    scores: Optional[Scores] = None
    transcript: Optional["Transcript"] = None
    
    # Metadata
    start_time: Optional[float] = None
    end_time: Optional[float] = None
    total_tokens: int = 0
    errors: List[str] = Field(default_factory=list)

class TranscriptEntry(BaseModel):
    """Single entry in the conversation transcript"""
    speaker: str  # Shark name or "System"
    round_type: RoundType
    content: str
    timestamp: float
    metadata: Dict[str, Any] = Field(default_factory=dict)

class Transcript(BaseModel):
    """Complete conversation transcript"""
    entries: List[TranscriptEntry]
    summary: str
    key_moments: List[str] = Field(default_factory=list)
    total_duration: float = 0.0

# Utility functions for schema manipulation
def create_empty_pipeline_state(pitch: str, mode: Mode = Mode.SERIOUS) -> PipelineState:
    """Create initial pipeline state"""
    return PipelineState(
        original_pitch=pitch,
        mode=mode,
        rounds={
            RoundType.CANONICALIZATION: RoundState(
                round_type=RoundType.CANONICALIZATION,
                participating_sharks=[]
            ),
            RoundType.INITIAL: RoundState(
                round_type=RoundType.INITIAL,
                participating_sharks=list(SharkId)
            ),
            RoundType.INTERROGATION: RoundState(
                round_type=RoundType.INTERROGATION,
                participating_sharks=list(SharkId)
            ),
            RoundType.CROSS_TALK: RoundState(
                round_type=RoundType.CROSS_TALK,
                participating_sharks=list(SharkId)
            ),
            RoundType.OFFER: RoundState(
                round_type=RoundType.OFFER,
                participating_sharks=list(SharkId)
            ),
            RoundType.SYNTHESIS: RoundState(
                round_type=RoundType.SYNTHESIS,
                participating_sharks=[]
            )
        }
    )

def extract_assumptions(text: str) -> List[str]:
    """Extract assumption statements from text"""
    assumptions = []
    lines = text.split('\n')
    for line in lines:
        if 'assumption:' in line.lower() or 'assuming' in line.lower():
            assumptions.append(line.strip())
    return assumptions

def calculate_implied_valuation(amount: float, equity_pct: float) -> float:
    """Calculate implied post-money valuation"""
    if equity_pct <= 0:
        return 0.0
    return amount / (equity_pct / 100.0)

# JSON serialization helpers
def serialize_for_llm(obj) -> str:
    """Serialize Pydantic model or dict for LLM consumption"""
    if hasattr(obj, 'model_dump'):
        # Pydantic v2 model
        return json.dumps(obj.model_dump(), indent=2, ensure_ascii=False)
    elif hasattr(obj, 'dict'):
        # Pydantic v1 model (fallback)
        return json.dumps(obj.dict(), indent=2, ensure_ascii=False)
    elif isinstance(obj, dict):
        # Already a dictionary
        return json.dumps(obj, indent=2, ensure_ascii=False)
    else:
        # Try to convert to dict
        return json.dumps(obj, indent=2, ensure_ascii=False)

def parse_llm_response(response_text: str, target_model: type) -> BaseModel:
    """Parse LLM response into structured model"""
    try:
        # Try to extract JSON from response
        if '```json' in response_text:
            json_start = response_text.find('```json') + 7
            json_end = response_text.find('```', json_start)
            json_text = response_text[json_start:json_end].strip()
        else:
            json_text = response_text.strip()
        
        data = json.loads(json_text)
        return target_model(**data)
    except Exception as e:
        raise ValueError(f"Failed to parse LLM response into {target_model.__name__}: {e}")

# Export all models
__all__ = [
    # Enums
    "BusinessCategory", "CustomerType", "PricingModel", "Mode", "RoundType", 
    "SharkId", "InvestmentDecision",
    
    # Core models
    "PricingInfo", "CostStructure", "TractionMetrics", "PitchBrief",
    "SharkTake", "Offer", "JointOffer", "DealSummary", "Scores",
    
    # State models
    "RoundState", "InterrogationSummary", "CrossTalkExchange", "CrossTalkSummary",
    "PipelineState", "TranscriptEntry", "Transcript",
    
    # Utility functions
    "create_empty_pipeline_state", "extract_assumptions", "calculate_implied_valuation",
    "serialize_for_llm", "parse_llm_response"
]
