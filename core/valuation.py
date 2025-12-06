"""
Valuation engine for AI Shark Tank system.
Implements category-specific valuation heuristics and unit economics validation.
"""

import math
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass
from enum import Enum

from .schemas import (
    PitchBrief, BusinessCategory, TractionMetrics, 
    CostStructure, SharkId, Offer, InvestmentDecision
)

def safe_get_attr(obj, attr_path: str, default=None):
    """Safely get nested attribute from object or dict"""
    if isinstance(obj, dict):
        # Handle nested attributes like 'traction.revenue_monthly'
        keys = attr_path.split('.')
        current = obj
        for key in keys:
            if isinstance(current, dict):
                current = current.get(key, {})
            else:
                current = getattr(current, key, {}) if hasattr(current, key) else {}
            if current == {}:
                return default
        return current if current != {} else default
    else:
        # Handle object attributes
        keys = attr_path.split('.')
        current = obj
        for key in keys:
            current = getattr(current, key, None)
            if current is None:
                return default
        return current

class ValuationMethod(Enum):
    """Different valuation approaches"""
    REVENUE_MULTIPLE = "revenue_multiple"
    ARR_MULTIPLE = "arr_multiple"
    GMV_MULTIPLE = "gmv_multiple"
    DCF_SIMPLE = "dcf_simple"
    MARKET_COMP = "market_comp"
    RISK_ADJUSTED = "risk_adjusted"

@dataclass
class ValuationRange:
    """Valuation range with explanation"""
    low: float
    mid: float
    high: float
    method: ValuationMethod
    assumptions: List[str]
    confidence: float  # 0.0 to 1.0

@dataclass
class UnitEconomics:
    """Unit economics analysis"""
    cac: Optional[float] = None  # Customer Acquisition Cost
    ltv: Optional[float] = None  # Lifetime Value
    ltv_cac_ratio: Optional[float] = None
    payback_months: Optional[float] = None
    gross_margin: Optional[float] = None
    contribution_margin: Optional[float] = None
    valid: bool = True
    issues: List[str] = None
    
    def __post_init__(self):
        if self.issues is None:
            self.issues = []

class ValuationEngine:
    """
    Core valuation engine implementing category-specific heuristics.
    
    Based on PRD section 9: Valuation & Calculation Module
    """
    
    def __init__(self, config_path: Optional[str] = None):
        # Default valuation multiples and thresholds
        self.category_config = {
            BusinessCategory.SAAS: {
                "arr_multiple_range": (3.0, 8.0),
                "gross_margin_min": 0.80,
                "ltv_cac_min": 3.0,
                "payback_max_months": 12,
                "growth_rate_min": 0.20  # 20% monthly
            },
            BusinessCategory.MARKETPLACE: {
                "gmv_multiple_range": (1.0, 3.0),
                "take_rate_min": 0.15,
                "ltv_cac_min": 3.0,
                "payback_max_months": 18,
                "liquidity_threshold": 0.10  # 10% of supply has transactions
            },
            BusinessCategory.D2C: {
                "revenue_multiple_range": (1.0, 3.0),
                "gross_margin_min": 0.60,
                "ltv_cac_min": 3.0,
                "payback_max_months": 12,
                "repeat_rate_min": 0.25
            },
            BusinessCategory.HEALTH: {
                "revenue_multiple_range": (1.5, 4.0),
                "regulatory_discount": 0.20,
                "timeline_extension": 1.5,
                "compliance_cost_factor": 1.20
            },
            BusinessCategory.FINTECH: {
                "revenue_multiple_range": (2.0, 6.0),
                "regulatory_discount": 0.15,
                "ltv_cac_min": 4.0,  # Higher for fintech
                "payback_max_months": 18
            },
            BusinessCategory.FOOD: {
                "revenue_multiple_range": (1.5, 4.0),
                "gross_margin_min": 0.40,
                "ltv_cac_min": 2.0,
                "payback_max_months": 12,
                "growth_rate_min": 0.10
            },
            BusinessCategory.MOBILITY: {
                "revenue_multiple_range": (2.0, 5.0),
                "gross_margin_min": 0.30,
                "ltv_cac_min": 2.5,
                "payback_max_months": 18,
                "growth_rate_min": 0.20
            },
            BusinessCategory.OTHER: {
                "revenue_multiple_range": (1.0, 3.0),
                "gross_margin_min": 0.50,
                "ltv_cac_min": 2.5,
                "payback_max_months": 15,
                "growth_rate_min": 0.15
            }
        }
        
        # Default assumptions for missing data
        self.default_assumptions = {
            "cac_d2c": 500,  # INR
            "cac_b2b": 15000,  # INR
            "ltv_d2c": 2000,  # INR
            "ltv_b2b": 50000,  # INR
            "gross_margin_d2c": 0.60,
            "gross_margin_saas": 0.85,
            "churn_rate_monthly": 0.05,
            "growth_rate_monthly": 0.15
        }
    
    def calculate_valuation(
        self, 
        pitch_brief,  # Can be PitchBrief object or dict
        use_assumptions: bool = True
    ) -> ValuationRange:
        """
        Calculate valuation range for a business pitch.
        
        Args:
            pitch_brief: Structured pitch data
            use_assumptions: Whether to use default assumptions for missing data
            
        Returns:
            ValuationRange with low/mid/high estimates
        """
        # Handle both dict and object formats
        if isinstance(pitch_brief, dict):
            category = pitch_brief.get('category', BusinessCategory.OTHER)
            traction = pitch_brief.get('traction', {})
        else:
            category = getattr(pitch_brief, 'category', BusinessCategory.OTHER)
            traction = getattr(pitch_brief, 'traction', {})
        
        # Coerce category to enum if provided as string
        if isinstance(category, str):
            try:
                category = BusinessCategory(category)
            except Exception:
                category = BusinessCategory.OTHER
        
        # Get category-specific configuration
        config = self.category_config.get(category, self.category_config[BusinessCategory.OTHER])
        
        # Determine valuation method based on category and available data
        method = self._select_valuation_method(pitch_brief)
        
        # Calculate base valuation using appropriate method
        if method == ValuationMethod.ARR_MULTIPLE:
            return self._calculate_arr_valuation(pitch_brief, config, use_assumptions)
        elif method == ValuationMethod.GMV_MULTIPLE:
            return self._calculate_gmv_valuation(pitch_brief, config, use_assumptions)
        elif method == ValuationMethod.REVENUE_MULTIPLE:
            return self._calculate_revenue_valuation(pitch_brief, config, use_assumptions)
        else:
            return self._calculate_risk_adjusted_valuation(pitch_brief, config, use_assumptions)
    
    def _select_valuation_method(self, pitch_brief) -> ValuationMethod:
        """Select appropriate valuation method based on business type and data"""
        category = safe_get_attr(pitch_brief, 'category', BusinessCategory.OTHER)
        revenue_monthly = safe_get_attr(pitch_brief, 'traction.revenue_monthly')
        
        if category == BusinessCategory.SAAS and revenue_monthly:
            return ValuationMethod.ARR_MULTIPLE
        elif category == BusinessCategory.MARKETPLACE:
            return ValuationMethod.GMV_MULTIPLE
        elif safe_get_attr(pitch_brief, 'traction.revenue_annual') or safe_get_attr(pitch_brief, 'traction.revenue_monthly'):
            return ValuationMethod.REVENUE_MULTIPLE
        else:
            return ValuationMethod.RISK_ADJUSTED
    
    def _calculate_arr_valuation(
        self, 
        pitch_brief: PitchBrief, 
        config: Dict[str, Any],
        use_assumptions: bool
    ) -> ValuationRange:
        """Calculate SaaS valuation using ARR multiple"""
        assumptions = []
        
        # Get or estimate ARR
        if pitch_brief.traction.revenue_monthly:
            arr = pitch_brief.traction.revenue_monthly * 12
        elif pitch_brief.traction.revenue_annual:
            arr = pitch_brief.traction.revenue_annual
        elif use_assumptions:
            # Estimate based on pricing and users
            arr = self._estimate_arr(pitch_brief, assumptions)
        else:
            raise ValueError("Insufficient revenue data for ARR valuation")
        
        # Get multiple range
        multiple_low, multiple_high = config["arr_multiple_range"]
        
        # Adjust multiples based on business quality
        growth_factor = self._calculate_growth_factor(pitch_brief, assumptions)
        margin_factor = self._calculate_margin_factor(pitch_brief, config, assumptions)
        
        adjusted_low = multiple_low * growth_factor * margin_factor
        adjusted_high = multiple_high * growth_factor * margin_factor
        adjusted_mid = (adjusted_low + adjusted_high) / 2
        
        # Calculate range
        low_val = arr * adjusted_low
        high_val = arr * adjusted_high
        mid_val = arr * adjusted_mid
        
        assumptions.append(f"ARR estimated at ₹{arr:,.0f}")
        assumptions.append(f"Multiple range: {adjusted_low:.1f}x - {adjusted_high:.1f}x")
        
        return ValuationRange(
            low=low_val,
            mid=mid_val, 
            high=high_val,
            method=ValuationMethod.ARR_MULTIPLE,
            assumptions=assumptions,
            confidence=0.7 if pitch_brief.traction.revenue_monthly else 0.4
        )
    
    def _calculate_gmv_valuation(
        self, 
        pitch_brief: PitchBrief, 
        config: Dict[str, Any],
        use_assumptions: bool
    ) -> ValuationRange:
        """Calculate marketplace valuation using GMV multiple"""
        assumptions = []
        
        # Estimate GMV and take rate
        gmv, take_rate = self._estimate_marketplace_metrics(pitch_brief, assumptions, use_assumptions)
        
        # Calculate revenue
        revenue = gmv * take_rate
        assumptions.append(f"GMV estimated at ₹{gmv:,.0f}")
        assumptions.append(f"Take rate assumed at {take_rate:.1%}")
        assumptions.append(f"Marketplace revenue: ₹{revenue:,.0f}")
        
        # Apply multiple
        multiple_low, multiple_high = config["gmv_multiple_range"]
        
        # Adjust for liquidity and network effects
        liquidity_factor = self._estimate_liquidity_factor(pitch_brief, assumptions)
        
        adjusted_low = multiple_low * liquidity_factor
        adjusted_high = multiple_high * liquidity_factor
        
        low_val = revenue * adjusted_low
        high_val = revenue * adjusted_high
        mid_val = (low_val + high_val) / 2
        
        return ValuationRange(
            low=low_val,
            mid=mid_val,
            high=high_val, 
            method=ValuationMethod.GMV_MULTIPLE,
            assumptions=assumptions,
            confidence=0.5  # Marketplaces are harder to value early
        )
    
    def _calculate_revenue_valuation(
        self, 
        pitch_brief: PitchBrief, 
        config: Dict[str, Any],
        use_assumptions: bool
    ) -> ValuationRange:
        """Calculate valuation using revenue multiple"""
        assumptions = []
        
        # Get annual revenue
        if pitch_brief.traction.revenue_annual:
            revenue = pitch_brief.traction.revenue_annual
        elif pitch_brief.traction.revenue_monthly:
            revenue = pitch_brief.traction.revenue_monthly * 12
            assumptions.append("Annual revenue extrapolated from monthly")
        elif use_assumptions:
            revenue = self._estimate_revenue(pitch_brief, assumptions)
        else:
            raise ValueError("Insufficient revenue data")
        
        # Get multiple range
        multiple_low, multiple_high = config.get("revenue_multiple_range", (1.0, 3.0))
        
        # Adjust for growth and margins
        growth_factor = self._calculate_growth_factor(pitch_brief, assumptions)
        margin_factor = self._calculate_margin_factor(pitch_brief, config, assumptions)
        
        adjusted_low = multiple_low * growth_factor * margin_factor
        adjusted_high = multiple_high * growth_factor * margin_factor
        
        low_val = revenue * adjusted_low
        high_val = revenue * adjusted_high
        mid_val = (low_val + high_val) / 2
        
        assumptions.append(f"Annual revenue: ₹{revenue:,.0f}")
        assumptions.append(f"Multiple range: {adjusted_low:.1f}x - {adjusted_high:.1f}x")
        
        return ValuationRange(
            low=low_val,
            mid=mid_val,
            high=high_val,
            method=ValuationMethod.REVENUE_MULTIPLE,
            assumptions=assumptions,
            confidence=0.6
        )
    
    def _calculate_risk_adjusted_valuation(
        self, 
        pitch_brief: PitchBrief, 
        config: Dict[str, Any],
        use_assumptions: bool
    ) -> ValuationRange:
        """Calculate pre-revenue valuation using risk adjustment"""
        assumptions = []
        
        # Start with market-based baseline for category
        category = pitch_brief.category
        baseline_valuations = {
            BusinessCategory.SAAS: (2_000_000, 8_000_000),  # ₹20L - ₹80L
            BusinessCategory.D2C: (1_500_000, 5_000_000),   # ₹15L - ₹50L  
            BusinessCategory.MARKETPLACE: (3_000_000, 12_000_000),  # ₹30L - ₹1.2Cr
            BusinessCategory.HEALTH: (2_500_000, 10_000_000),  # ₹25L - ₹1Cr
            BusinessCategory.FINTECH: (4_000_000, 15_000_000),  # ₹40L - ₹1.5Cr
            BusinessCategory.FOOD: (1_000_000, 3_000_000),  # ₹10L - ₹30L
            BusinessCategory.MOBILITY: (2_000_000, 8_000_000),  # ₹20L - ₹80L
            BusinessCategory.OTHER: (1_000_000, 4_000_000)   # ₹10L - ₹40L
        }
        
        base_low, base_high = baseline_valuations.get(category, baseline_valuations[BusinessCategory.OTHER])
        
        # Apply risk adjustments
        execution_factor = self._calculate_execution_risk_factor(pitch_brief, assumptions)
        market_factor = self._calculate_market_risk_factor(pitch_brief, assumptions)
        
        # Regulatory discounts for health/fintech
        regulatory_factor = 1.0
        if category in [BusinessCategory.HEALTH, BusinessCategory.FINTECH]:
            regulatory_factor = 1.0 - config.get("regulatory_discount", 0.15)
            assumptions.append(f"Regulatory risk discount: {config.get('regulatory_discount', 0.15):.0%}")
        
        total_factor = execution_factor * market_factor * regulatory_factor
        
        low_val = base_low * total_factor
        high_val = base_high * total_factor 
        mid_val = (low_val + high_val) / 2
        
        # Handle both dict and object formats for category
        if isinstance(category, dict):
            category_value = category.get('value', 'other')
        elif hasattr(category, 'value'):
            category_value = category.value
        else:
            category_value = str(category)
        
        assumptions.append(f"Base range for {category_value}: ₹{base_low:,.0f} - ₹{base_high:,.0f}")
        assumptions.append(f"Risk adjustment factor: {total_factor:.2f}")
        
        return ValuationRange(
            low=low_val,
            mid=mid_val,
            high=high_val,
            method=ValuationMethod.RISK_ADJUSTED,
            assumptions=assumptions,
            confidence=0.3  # Low confidence for pre-revenue
        )
    
    def analyze_unit_economics(self, pitch_brief: PitchBrief) -> UnitEconomics:
        """
        Analyze unit economics and validate business model sustainability.
        
        Args:
            pitch_brief: Structured pitch data
            
        Returns:
            UnitEconomics analysis with validation
        """
        issues = []
        
        # Estimate or extract CAC
        cac = self._estimate_cac(pitch_brief)
        
        # Estimate or extract LTV  
        ltv = self._estimate_ltv(pitch_brief)
        
        # Calculate ratios
        ltv_cac_ratio = ltv / cac if cac > 0 else None
        
        # Estimate payback period
        payback_months = self._estimate_payback_months(pitch_brief, cac)
        
        # Get gross margin
        gross_margin = pitch_brief.costs.gross_margin
        if gross_margin is None:
            gross_margin = self._estimate_gross_margin(pitch_brief)
        
        # Validate unit economics
        valid = True
        
        # LTV/CAC ratio check
        if ltv_cac_ratio and ltv_cac_ratio < 3.0:
            issues.append(f"LTV/CAC ratio {ltv_cac_ratio:.1f} is below 3.0 threshold")
            valid = False
        
        # Payback period check  
        category_config = self.category_config.get(pitch_brief.category, {})
        max_payback = category_config.get("payback_max_months", 12)
        
        if payback_months and payback_months > max_payback:
            issues.append(f"Payback period {payback_months:.1f} months exceeds {max_payback} month threshold")
            valid = False
        
        # Gross margin check
        min_margin = category_config.get("gross_margin_min", 0.40)
        if gross_margin and gross_margin < min_margin:
            issues.append(f"Gross margin {gross_margin:.0%} below {min_margin:.0%} threshold")
            valid = False
        
        return UnitEconomics(
            cac=cac,
            ltv=ltv,
            ltv_cac_ratio=ltv_cac_ratio,
            payback_months=payback_months,
            gross_margin=gross_margin,
            valid=valid,
            issues=issues
        )
    
    def generate_shark_offer(
        self, 
        shark_id: SharkId, 
        pitch_brief,  # Can be PitchBrief object or dict
        valuation_range: ValuationRange,
        shark_preferences: Dict[str, Any]
    ) -> Optional[Offer]:
        """
        Generate investment offer for specific shark based on their preferences.
        
        Args:
            shark_id: Which shark is making the offer
            pitch_brief: Business pitch data
            valuation_range: Calculated valuation range
            shark_preferences: Shark-specific investment preferences
            
        Returns:
            Offer object or None if shark passes
        """
        # Get shark investment range
        min_ticket = shark_preferences.get("ticket_min_inr", 1_000_000)
        max_ticket = shark_preferences.get("ticket_max_inr", 10_000_000)
        min_equity = shark_preferences.get("equity_min_pct", 2.0)
        max_equity = shark_preferences.get("equity_max_pct", 15.0)
        
        # Determine investment decision based on shark's criteria
        should_invest = self._should_shark_invest(shark_id, pitch_brief, valuation_range, shark_preferences)
        
        if not should_invest:
            return Offer(
                shark_id=shark_id,
                decision=InvestmentDecision.OUT,
                reasoning=self._generate_pass_reasoning(shark_id, pitch_brief, valuation_range)
            )
        
        # Calculate offer terms
        target_valuation = valuation_range.mid  # Start with mid-point
        
        # Adjust valuation based on shark's preferences and risk tolerance
        shark_adjustment = self._calculate_shark_valuation_adjustment(shark_id, pitch_brief, shark_preferences)
        adjusted_valuation = target_valuation * shark_adjustment
        
        # Determine investment amount (preference for round numbers)
        amount = self._calculate_investment_amount(min_ticket, max_ticket, adjusted_valuation, pitch_brief)
        
        # Calculate equity percentage
        equity_pct = (amount / adjusted_valuation) * 100
        
        # Ensure equity is within shark's range
        equity_pct = max(min_equity, min(max_equity, equity_pct))
        
        # Recalculate implied valuation
        implied_valuation = amount / (equity_pct / 100)
        
        # Generate conditions
        conditions = self._generate_offer_conditions(shark_id, pitch_brief, shark_preferences)
        
        return Offer(
            shark_id=shark_id,
            decision=InvestmentDecision.INVEST,
            amount_inr=amount,
            equity_percentage=equity_pct,
            valuation_pre_money=implied_valuation - amount,
            valuation_post_money=implied_valuation,
            valuation_explanation=self._generate_valuation_explanation(
                adjusted_valuation, shark_adjustment, valuation_range
            ),
            conditions=conditions,
            reasoning=self._generate_invest_reasoning(shark_id, pitch_brief),
            confidence=0.7
        )
    
    # Helper methods for calculations
    def _estimate_arr(self, pitch_brief: PitchBrief, assumptions: List[str]) -> float:
        """Estimate ARR from available data"""
        if pitch_brief.pricing.price_point and pitch_brief.traction.users:
            monthly_revenue = pitch_brief.pricing.price_point * pitch_brief.traction.users
            assumptions.append(f"Monthly revenue estimated from {pitch_brief.traction.users} users × ₹{pitch_brief.pricing.price_point}")
            return monthly_revenue * 12
        else:
            # Very rough estimate based on category
            arr_estimate = 2_000_000  # ₹20L default
            assumptions.append(f"ARR conservatively estimated at ₹{arr_estimate:,.0f}")
            return arr_estimate
    
    def _estimate_marketplace_metrics(self, pitch_brief: PitchBrief, assumptions: List[str], use_assumptions: bool) -> Tuple[float, float]:
        """Estimate GMV and take rate for marketplace"""
        # Conservative assumptions for early marketplace
        if pitch_brief.traction.users:
            # Assume average transaction value and frequency
            avg_transaction = 2000  # ₹2000 per transaction
            monthly_transactions_per_user = 0.5  # 50% monthly activity
            monthly_gmv = pitch_brief.traction.users * avg_transaction * monthly_transactions_per_user
            annual_gmv = monthly_gmv * 12
        else:
            annual_gmv = 5_000_000  # ₹50L conservative estimate
            assumptions.append("GMV conservatively estimated at ₹50L annually")
        
        # Typical take rates by category
        take_rate = 0.15  # 15% default
        assumptions.append(f"Take rate assumed at {take_rate:.0%} (industry standard)")
        
        return annual_gmv, take_rate
    
    def _estimate_revenue(self, pitch_brief: PitchBrief, assumptions: List[str]) -> float:
        """Estimate annual revenue from available data"""
        if pitch_brief.pricing.price_point and pitch_brief.traction.users:
            if pitch_brief.pricing.model == "subscription":
                monthly_rev = pitch_brief.pricing.price_point * pitch_brief.traction.users
                revenue = monthly_rev * 12
                assumptions.append(f"Annual revenue from {pitch_brief.traction.users} subscribers × ₹{pitch_brief.pricing.price_point}/month")
            else:
                # Assume purchase frequency
                frequency = 3  # 3 purchases per year
                revenue = pitch_brief.pricing.price_point * pitch_brief.traction.users * frequency
                assumptions.append(f"Annual revenue assuming {frequency}x purchase frequency")
            return revenue
        else:
            # Category-based estimates
            revenue_estimates = {
                BusinessCategory.D2C: 1_500_000,  # ₹15L
                BusinessCategory.SAAS: 2_000_000,  # ₹20L
                BusinessCategory.OTHER: 1_000_000  # ₹10L
            }
            # Handle both dict and object formats
            if isinstance(pitch_brief, dict):
                category = pitch_brief.get('category', BusinessCategory.OTHER)
                if hasattr(category, 'value'):
                    category_value = category.value
                else:
                    category_value = str(category)
            else:
                category = getattr(pitch_brief, 'category', BusinessCategory.OTHER)
                if hasattr(category, 'value'):
                    category_value = category.value
                else:
                    category_value = 'other'
            
            revenue = revenue_estimates.get(category, 1_000_000)
            assumptions.append(f"Revenue conservatively estimated at ₹{revenue:,.0f} for {category_value}")
            return revenue
    
    def _calculate_growth_factor(self, pitch_brief: PitchBrief, assumptions: List[str]) -> float:
        """Calculate growth adjustment factor"""
        if pitch_brief.traction.growth_rate_monthly:
            monthly_growth = pitch_brief.traction.growth_rate_monthly
        else:
            monthly_growth = 0.15  # 15% default
            assumptions.append("Growth rate assumed at 15% monthly")
        
        # Convert monthly growth to annual and create factor
        annual_growth = (1 + monthly_growth) ** 12 - 1
        
        if annual_growth > 2.0:  # 200%+ growth
            return 1.5
        elif annual_growth > 1.0:  # 100%+ growth
            return 1.3
        elif annual_growth > 0.5:  # 50%+ growth
            return 1.1
        else:
            return 0.9  # Below 50% growth
    
    def _calculate_margin_factor(self, pitch_brief: PitchBrief, config: Dict[str, Any], assumptions: List[str]) -> float:
        """Calculate margin-based adjustment factor"""
        gross_margin = pitch_brief.costs.gross_margin
        if gross_margin is None:
            gross_margin = self._estimate_gross_margin(pitch_brief)
            assumptions.append(f"Gross margin estimated at {gross_margin:.0%}")
        
        min_margin = config.get("gross_margin_min", 0.60)
        
        if gross_margin >= min_margin + 0.20:  # 20% above minimum
            return 1.2
        elif gross_margin >= min_margin:
            return 1.0
        else:
            return 0.8  # Below threshold
    
    def _estimate_liquidity_factor(self, pitch_brief: PitchBrief, assumptions: List[str]) -> float:
        """Estimate marketplace liquidity factor"""
        # This would ideally look at supply/demand balance
        # For now, use simplified heuristics
        if pitch_brief.traction.users and pitch_brief.traction.users > 1000:
            return 1.1  # Some scale achieved
        else:
            assumptions.append("Liquidity discount applied for early-stage marketplace")
            return 0.7  # Early stage discount
    
    def _calculate_execution_risk_factor(self, pitch_brief: PitchBrief, assumptions: List[str]) -> float:
        """Calculate execution risk adjustment"""
        factor = 1.0
        
        # Traction signals
        if pitch_brief.traction.users and pitch_brief.traction.users > 100:
            factor *= 1.2  # Some traction
        
        if pitch_brief.traction.revenue_monthly and pitch_brief.traction.revenue_monthly > 50000:
            factor *= 1.3  # Revenue traction
        
        # Team and execution (would need more data in real system)
        assumptions.append(f"Execution risk factor: {factor:.2f}")
        return factor
    
    def _calculate_market_risk_factor(self, pitch_brief: PitchBrief, assumptions: List[str]) -> float:
        """Calculate market risk adjustment"""
        factor = 1.0
        
        # Competitive landscape
        if len(pitch_brief.competitors) > 5:
            factor *= 0.8  # Crowded market
            assumptions.append("Market risk discount for competitive landscape")
        
        # Geography advantages
        if "tier-1" in pitch_brief.geography.lower():
            factor *= 1.1
        
        return factor
    
    def _estimate_cac(self, pitch_brief: PitchBrief) -> float:
        """Estimate customer acquisition cost"""
        if pitch_brief.customer_type == "b2b":
            return self.default_assumptions["cac_b2b"]
        else:
            return self.default_assumptions["cac_d2c"]
    
    def _estimate_ltv(self, pitch_brief: PitchBrief) -> float:
        """Estimate customer lifetime value"""
        if pitch_brief.customer_type == "b2b":
            return self.default_assumptions["ltv_b2b"]
        else:
            return self.default_assumptions["ltv_d2c"]
    
    def _estimate_payback_months(self, pitch_brief: PitchBrief, cac: float) -> float:
        """Estimate CAC payback period"""
        if pitch_brief.pricing.price_point:
            monthly_revenue_per_customer = pitch_brief.pricing.price_point
            if pitch_brief.pricing.model != "subscription":
                # Assume some frequency for one-time purchases
                monthly_revenue_per_customer /= 3  # Quarterly purchases
            
            # Account for gross margin
            gross_margin = pitch_brief.costs.gross_margin or self._estimate_gross_margin(pitch_brief)
            monthly_contribution = monthly_revenue_per_customer * gross_margin
            
            return cac / monthly_contribution if monthly_contribution > 0 else 24
        else:
            return 12  # Default assumption
    
    def _estimate_gross_margin(self, pitch_brief: PitchBrief) -> float:
        """Estimate gross margin based on category"""
        category_margins = {
            BusinessCategory.SAAS: 0.85,
            BusinessCategory.D2C: 0.60,
            BusinessCategory.MARKETPLACE: 0.90,  # High margin on take rate
            BusinessCategory.HEALTH: 0.70,
            BusinessCategory.FINTECH: 0.75,
            BusinessCategory.FOOD: 0.40,
            BusinessCategory.MOBILITY: 0.30,
            BusinessCategory.OTHER: 0.50
        }
        return category_margins.get(pitch_brief.category, 0.60)
    
    # Shark-specific decision methods
    def _should_shark_invest(
        self, 
        shark_id: SharkId, 
        pitch_brief: PitchBrief, 
        valuation_range: ValuationRange,
        preferences: Dict[str, Any]
    ) -> bool:
        """Determine if shark should invest based on their criteria"""
        
        # Category preferences
        preferred_categories = preferences.get("preferred_categories", [])
        if preferred_categories:
            category_value = getattr(pitch_brief.category, 'value', str(pitch_brief.category))
            if category_value not in preferred_categories:
                return False
        
        # Valuation range check
        if valuation_range.mid > preferences.get("ticket_max_inr", 50_000_000) * 5:
            return False  # Too expensive
        
        # Unit economics check (especially for Ashneer)
        if shark_id == SharkId.ASHNEER:
            unit_econ = self.analyze_unit_economics(pitch_brief)
            if not unit_econ.valid:
                return False
        
        # Health/regulatory check (especially for Namita)
        if shark_id == SharkId.NAMITA:
            if pitch_brief.category == BusinessCategory.HEALTH:
                # Would need more regulatory validation
                return len(pitch_brief.constraints) == 0  # No regulatory issues flagged
        
        # Network effects check (especially for Anupam)
        if shark_id == SharkId.ANUPAM:
            if pitch_brief.category not in [BusinessCategory.SAAS, BusinessCategory.MARKETPLACE]:
                return False  # Prefers platform businesses
        
        return True  # Default to interested
    
    def _calculate_shark_valuation_adjustment(
        self, 
        shark_id: SharkId, 
        pitch_brief: PitchBrief,
        preferences: Dict[str, Any]
    ) -> float:
        """Calculate shark-specific valuation adjustment"""
        
        # Shark-specific conservatism
        conservatism = {
            SharkId.ASHNEER: 0.8,  # Most conservative
            SharkId.NAMITA: 0.85,
            SharkId.VINEETA: 0.9,
            SharkId.PEYUSH: 0.95,
            SharkId.AMAN: 1.0,
            SharkId.ANUPAM: 1.05   # Slight premium for platform plays
        }
        
        return conservatism.get(shark_id, 0.9)
    
    def _calculate_investment_amount(
        self, 
        min_ticket: float, 
        max_ticket: float, 
        valuation: float,
        pitch_brief: PitchBrief
    ) -> float:
        """Calculate appropriate investment amount"""
        
        # Start with ask amount if reasonable
        if pitch_brief.ask_amount and min_ticket <= pitch_brief.ask_amount <= max_ticket:
            return pitch_brief.ask_amount
        
        # Otherwise use valuation-based calculation
        target_equity = 8.0  # Target 8% equity
        calculated_amount = valuation * (target_equity / 100)
        
        # Round to nearest 500k for clean numbers
        rounded_amount = round(calculated_amount / 500_000) * 500_000
        
        # Clamp to shark's range
        return max(min_ticket, min(max_ticket, rounded_amount))
    
    def _generate_offer_conditions(
        self, 
        shark_id: SharkId, 
        pitch_brief: PitchBrief,
        preferences: Dict[str, Any]
    ) -> List[str]:
        """Generate shark-specific offer conditions"""
        conditions = []
        
        # Standard conditions
        conditions.append("Due diligence completion")
        
        # Shark-specific conditions
        if shark_id == SharkId.PEYUSH:
            conditions.append("Customer satisfaction metrics tracking")
            conditions.append("Operational scalability plan")
        elif shark_id == SharkId.AMAN:
            conditions.append("Brand building and marketing strategy execution")
        elif shark_id == SharkId.NAMITA and pitch_brief.category == BusinessCategory.HEALTH:
            conditions.append("Regulatory approvals and safety certifications")
        elif shark_id == SharkId.ASHNEER:
            conditions.append("Positive unit economics within 6 months")
            conditions.append("Monthly financial reporting")
        
        return conditions
    
    def _generate_valuation_explanation(
        self, 
        valuation: float, 
        adjustment: float, 
        valuation_range: ValuationRange
    ) -> str:
        """Generate explanation for valuation logic"""
        method_explanation = {
            ValuationMethod.ARR_MULTIPLE: "Based on ARR multiple for SaaS businesses",
            ValuationMethod.REVENUE_MULTIPLE: "Based on revenue multiple for the category",
            ValuationMethod.GMV_MULTIPLE: "Based on GMV and take rate for marketplace",
            ValuationMethod.RISK_ADJUSTED: "Risk-adjusted valuation for pre-revenue stage"
        }
        
        base_explanation = method_explanation.get(valuation_range.method, "Category-based valuation")
        
        return f"{base_explanation}. Adjusted for execution risk and market positioning. " \
               f"Valuation range: ₹{valuation_range.low:,.0f} - ₹{valuation_range.high:,.0f}"
    
    def _generate_pass_reasoning(
        self, 
        shark_id: SharkId, 
        pitch_brief: PitchBrief, 
        valuation_range: ValuationRange
    ) -> str:
        """Generate reasoning for passing on investment"""
        reasons = {
            SharkId.ASHNEER: "Unit economics don't support sustainable profitability path",
            SharkId.NAMITA: "Regulatory risks and compliance requirements too high",
            SharkId.ANUPAM: "Limited network effects and platform scalability",
            SharkId.VINEETA: "Unclear product-market fit and customer retention signals",
            SharkId.PEYUSH: "Operational complexity exceeds current execution capability", 
            SharkId.AMAN: "Brand differentiation insufficient for competitive market"
        }
        
        return reasons.get(shark_id, "Investment doesn't align with portfolio focus")
    
    def _generate_invest_reasoning(
        self, 
        shark_id: SharkId, 
        pitch_brief: PitchBrief
    ) -> str:
        """Generate reasoning for investment decision"""
        reasons = {
            SharkId.AMAN: "Strong brand building potential with my marketing expertise",
            SharkId.PEYUSH: "Scalable operations with customer-centric approach",
            SharkId.NAMITA: "Positive impact potential with proper compliance framework",
            SharkId.VINEETA: "Clear product-market fit signals and customer love",
            SharkId.ANUPAM: "Platform dynamics and network effects opportunity",
            SharkId.ASHNEER: "Solid unit economics with clear path to profitability"
        }
        
        return reasons.get(shark_id, "Aligns with investment thesis and portfolio strategy")

# Global valuation engine instance
_valuation_engine: Optional[ValuationEngine] = None

def get_valuation_engine() -> ValuationEngine:
    """Get or create global valuation engine instance"""
    global _valuation_engine
    if _valuation_engine is None:
        _valuation_engine = ValuationEngine()
    return _valuation_engine

__all__ = [
    "ValuationEngine", "ValuationRange", "UnitEconomics", "ValuationMethod",
    "get_valuation_engine"
]
