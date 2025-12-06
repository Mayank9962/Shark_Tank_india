"""
Pitch canonicalizer node that converts raw user input into structured PitchBrief.
First step in the LangGraph pipeline.
"""

import json
import logging
from typing import Dict, Any, List, Optional

from ..schemas import PitchBrief, BusinessCategory, CustomerType, PricingModel, PricingInfo, CostStructure, TractionMetrics
from ..prompts import get_prompt_builder
from ..safety import sanitize_user_input, validate_business_idea
from adapters import chat_with_llm

logger = logging.getLogger(__name__)

class PitchCanonicalizerNode:
    """
    Node that converts raw pitch input into structured PitchBrief format.
    
    Handles:
    - Input sanitization and validation
    - Structure extraction from free-form text
    - Category classification
    - Missing data identification
    """
    
    def __init__(self):
        self.prompt_builder = get_prompt_builder()
    
    def process(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """
        Convert raw pitch to structured PitchBrief.
        
        Args:
            state: Pipeline state containing original_pitch and structured_input
            
        Returns:
            Updated state with pitch_brief
        """
        try:
            # Extract inputs
            original_pitch = state.get("original_pitch", "")
            structured_input = state.get("structured_input", {})
            
            # Sanitize input
            sanitized_pitch, safety_issues = sanitize_user_input(original_pitch)
            
            # Validate business content
            is_valid, validation_issues = validate_business_idea(sanitized_pitch)
            
            if not is_valid:
                logger.warning(f"Business validation issues: {validation_issues}")
                state["errors"] = state.get("errors", []) + validation_issues
            
            # Generate structured pitch brief
            pitch_brief = self._canonicalize_pitch(sanitized_pitch, structured_input)
            
            # Update state
            state["pitch_brief"] = pitch_brief
            state["canonicalization_completed"] = True
            
            if safety_issues:
                state["safety_issues"] = safety_issues
                logger.info(f"Input sanitization applied: {safety_issues}")
            
            logger.info(f"Pitch canonicalized: {pitch_brief.category.value} business with {len(pitch_brief.unknowns)} unknowns")
            
            return state
            
        except Exception as e:
            error_msg = f"Pitch canonicalization failed: {str(e)}"
            logger.error(error_msg)
            state["errors"] = state.get("errors", []) + [error_msg]
            
            # Create fallback pitch brief
            state["pitch_brief"] = self._create_fallback_pitch_brief(original_pitch)
            return state
    
    def _canonicalize_pitch(self, pitch_text: str, structured_fields: Dict[str, Any]) -> PitchBrief:
        """
        Use LLM to extract structured information from pitch.
        
        Args:
            pitch_text: Sanitized pitch text
            structured_fields: Additional structured form data
            
        Returns:
            PitchBrief object with extracted information
        """
        try:
            # Build canonicalization prompt
            prompt_messages = self.prompt_builder.build_canonicalizer_prompt(
                pitch_text, structured_fields
            )
            
            # Get LLM response
            response = chat_with_llm(
                prompt_blocks=prompt_messages,
                temperature=0.3,  # Lower temperature for consistent extraction
                max_tokens=1500
            )
            
            if response.get("success"):
                # Parse LLM response into PitchBrief
                pitch_brief = self._parse_canonicalization_response(
                    response["content"], pitch_text, structured_fields
                )
                return pitch_brief
            else:
                logger.warning(f"LLM canonicalization failed: {response.get('error')}")
                return self._extract_with_fallback_rules(pitch_text, structured_fields)
                
        except Exception as e:
            logger.error(f"Canonicalization error: {e}")
            return self._extract_with_fallback_rules(pitch_text, structured_fields)
    
    def _parse_canonicalization_response(
        self, 
        response_content: str, 
        original_pitch: str,
        structured_fields: Dict[str, Any]
    ) -> PitchBrief:
        """Parse LLM response into PitchBrief object"""
        
        try:
            # Try to extract JSON from response
            import re
            json_match = re.search(r'\{.*\}', response_content, re.DOTALL)
            
            if json_match:
                data = json.loads(json_match.group())
                
                # Extract and validate fields
                pitch_brief = PitchBrief(
                    idea=data.get("idea", original_pitch)[:500],  # Limit length
                    category=self._parse_category(data.get("category")),
                    customer_type=self._parse_customer_type(data.get("customer_type")),
                    pricing=self._parse_pricing(data.get("pricing", {})),
                    costs=self._parse_costs(data.get("costs", {})),
                    acquisition_channels=data.get("acquisition_channels", []),
                    competitors=data.get("competitors", []),
                    geography=data.get("geography", "Unknown"),
                    traction=self._parse_traction(data.get("traction", {})),
                    constraints=data.get("constraints", []),
                    unknowns=data.get("unknowns", []),
                    ask_amount=self._parse_float(data.get("ask_amount")),
                    ask_equity=self._parse_float(data.get("ask_equity"))
                )
                
                return pitch_brief
                
        except Exception as e:
            logger.warning(f"Failed to parse LLM canonicalization response: {e}")
        
        # Fallback to rule-based extraction
        return self._extract_with_fallback_rules(original_pitch, structured_fields)
    
    def _extract_with_fallback_rules(self, pitch_text: str, structured_fields: Dict[str, Any]) -> PitchBrief:
        """Extract pitch information using rule-based fallback"""
        
        # Use structured fields if available, otherwise extract from text
        pitch_brief = PitchBrief(
            idea=pitch_text[:500],  # Limit idea length
            category=self._detect_category(pitch_text, structured_fields),
            customer_type=self._detect_customer_type(pitch_text, structured_fields),
            pricing=self._extract_pricing_info(pitch_text, structured_fields),
            costs=self._extract_cost_info(pitch_text, structured_fields),
            acquisition_channels=self._extract_channels(pitch_text, structured_fields),
            competitors=self._extract_competitors(pitch_text, structured_fields),
            geography=structured_fields.get("geography", self._detect_geography(pitch_text)),
            traction=self._extract_traction_info(pitch_text, structured_fields),
            constraints=self._detect_constraints(pitch_text),
            unknowns=self._identify_unknowns(pitch_text, structured_fields),
            ask_amount=self._extract_ask_amount(pitch_text, structured_fields),
            ask_equity=self._extract_ask_equity(pitch_text, structured_fields)
        )
        
        return pitch_brief
    
    def _parse_category(self, category_str: Optional[str]) -> BusinessCategory:
        """Parse business category from string"""
        if not category_str:
            return BusinessCategory.OTHER
        
        category_lower = category_str.lower()
        category_mapping = {
            "saas": BusinessCategory.SAAS,
            "software": BusinessCategory.SAAS,
            "marketplace": BusinessCategory.MARKETPLACE,
            "platform": BusinessCategory.MARKETPLACE,
            "d2c": BusinessCategory.D2C,
            "ecommerce": BusinessCategory.D2C,
            "e-commerce": BusinessCategory.D2C,
            "health": BusinessCategory.HEALTH,
            "healthcare": BusinessCategory.HEALTH,
            "medical": BusinessCategory.HEALTH,
            "fintech": BusinessCategory.FINTECH,
            "financial": BusinessCategory.FINTECH,
            "food": BusinessCategory.FOOD,
            "restaurant": BusinessCategory.FOOD,
            "mobility": BusinessCategory.MOBILITY,
            "transport": BusinessCategory.MOBILITY
        }
        
        for key, value in category_mapping.items():
            if key in category_lower:
                return value
        
        return BusinessCategory.OTHER
    
    def _parse_customer_type(self, customer_str: Optional[str]) -> CustomerType:
        """Parse customer type from string"""
        if not customer_str:
            return CustomerType.UNKNOWN
        
        customer_lower = customer_str.lower()
        if "b2c" in customer_lower or "consumer" in customer_lower:
            return CustomerType.B2C
        elif "b2b" in customer_lower or "business" in customer_lower:
            return CustomerType.B2B
        elif "b2b2c" in customer_lower:
            return CustomerType.B2B2C
        elif "mixed" in customer_lower:
            return CustomerType.MIXED
        
        return CustomerType.UNKNOWN
    
    def _parse_pricing(self, pricing_data: Dict[str, Any]) -> PricingInfo:
        """Parse pricing information"""
        return PricingInfo(
            currency=pricing_data.get("currency", "INR"),
            model=self._parse_pricing_model(pricing_data.get("model")),
            price_point=self._parse_float(pricing_data.get("price_point")),
            description=pricing_data.get("description")
        )
    
    def _parse_pricing_model(self, model_str: Optional[str]) -> PricingModel:
        """Parse pricing model from string"""
        if not model_str:
            return PricingModel.UNKNOWN
        
        model_lower = model_str.lower()
        if "subscription" in model_lower or "monthly" in model_lower:
            return PricingModel.SUBSCRIPTION
        elif "one-time" in model_lower or "purchase" in model_lower:
            return PricingModel.ONE_TIME
        elif "freemium" in model_lower:
            return PricingModel.FREEMIUM
        elif "commission" in model_lower or "take rate" in model_lower:
            return PricingModel.COMMISSION
        elif "hybrid" in model_lower:
            return PricingModel.HYBRID
        
        return PricingModel.UNKNOWN
    
    def _parse_costs(self, costs_data: Dict[str, Any]) -> CostStructure:
        """Parse cost structure information"""
        return CostStructure(
            cogs_percentage=self._parse_float(costs_data.get("cogs_percentage")),
            fixed_costs=self._parse_float(costs_data.get("fixed_costs")),
            variable_costs=self._parse_float(costs_data.get("variable_costs")),
            gross_margin=self._parse_float(costs_data.get("gross_margin"))
        )
    
    def _parse_traction(self, traction_data: Dict[str, Any]) -> TractionMetrics:
        """Parse traction metrics"""
        return TractionMetrics(
            users=self._parse_int(traction_data.get("users")),
            revenue_monthly=self._parse_float(traction_data.get("revenue_monthly")),
            revenue_annual=self._parse_float(traction_data.get("revenue_annual")),
            growth_rate_monthly=self._parse_float(traction_data.get("growth_rate_monthly")),
            churn_rate=self._parse_float(traction_data.get("churn_rate")),
            nps_score=self._parse_float(traction_data.get("nps_score"))
        )
    
    def _parse_float(self, value: Any) -> Optional[float]:
        """Safely parse float value"""
        if value is None:
            return None
        try:
            return float(value)
        except (ValueError, TypeError):
            return None
    
    def _parse_int(self, value: Any) -> Optional[int]:
        """Safely parse integer value"""
        if value is None:
            return None
        try:
            return int(float(value))  # Convert via float to handle string numbers
        except (ValueError, TypeError):
            return None
    
    # Rule-based extraction methods
    def _detect_category(self, text: str, structured: Dict[str, Any]) -> BusinessCategory:
        """Detect business category from text"""
        if "category" in structured:
            return self._parse_category(structured["category"])
        
        text_lower = text.lower()
        
        # SaaS indicators
        if any(word in text_lower for word in ["saas", "software", "platform", "api", "dashboard"]):
            return BusinessCategory.SAAS
        
        # Marketplace indicators
        if any(word in text_lower for word in ["marketplace", "connect", "buyers", "sellers", "platform"]):
            return BusinessCategory.MARKETPLACE
        
        # D2C indicators
        if any(word in text_lower for word in ["ecommerce", "online store", "direct", "consumer"]):
            return BusinessCategory.D2C
        
        # Health indicators
        if any(word in text_lower for word in ["health", "medical", "doctor", "patient", "wellness"]):
            return BusinessCategory.HEALTH
        
        # Fintech indicators
        if any(word in text_lower for word in ["payment", "lending", "banking", "financial", "money"]):
            return BusinessCategory.FINTECH
        
        # Food indicators
        if any(word in text_lower for word in ["food", "restaurant", "delivery", "kitchen", "meal"]):
            return BusinessCategory.FOOD
        
        return BusinessCategory.OTHER
    
    def _detect_customer_type(self, text: str, structured: Dict[str, Any]) -> CustomerType:
        """Detect customer type from text"""
        if "customer_type" in structured:
            return self._parse_customer_type(structured["customer_type"])
        
        text_lower = text.lower()
        
        if any(word in text_lower for word in ["business", "enterprise", "company", "b2b"]):
            return CustomerType.B2B
        elif any(word in text_lower for word in ["consumer", "individual", "personal", "b2c"]):
            return CustomerType.B2C
        
        return CustomerType.UNKNOWN
    
    def _extract_pricing_info(self, text: str, structured: Dict[str, Any]) -> PricingInfo:
        """Extract pricing information"""
        import re
        
        # Look for price mentions
        price_pattern = r'₹\s*(\d+(?:,\d+)*)'
        price_matches = re.findall(price_pattern, text)
        
        price_point = None
        if price_matches:
            # Take the first price mention, remove commas
            price_point = float(price_matches[0].replace(',', ''))
        elif "pricing" in structured:
            price_point = self._parse_float(structured["pricing"])
        
        # Detect pricing model
        model = PricingModel.UNKNOWN
        text_lower = text.lower()
        if any(word in text_lower for word in ["monthly", "subscription", "recurring"]):
            model = PricingModel.SUBSCRIPTION
        elif any(word in text_lower for word in ["one-time", "purchase", "buy"]):
            model = PricingModel.ONE_TIME
        
        return PricingInfo(
            currency="INR",
            model=model,
            price_point=price_point
        )
    
    def _extract_cost_info(self, text: str, structured: Dict[str, Any]) -> CostStructure:
        """Extract cost structure information"""
        import re
        
        # Look for margin mentions
        margin_pattern = r'(\d+)%?\s*margin'
        margin_matches = re.findall(margin_pattern, text.lower())
        
        gross_margin = None
        if margin_matches:
            gross_margin = float(margin_matches[0]) / 100
        elif "gross_margin" in structured:
            gross_margin = self._parse_float(structured["gross_margin"])
        
        return CostStructure(gross_margin=gross_margin)
    
    def _extract_channels(self, text: str, structured: Dict[str, Any]) -> List[str]:
        """Extract acquisition channels"""
        channels = []
        text_lower = text.lower()
        
        channel_keywords = {
            "paid": ["ads", "advertising", "google", "facebook", "paid"],
            "organic": ["seo", "content", "blog", "organic"],
            "social": ["social", "instagram", "twitter", "linkedin"],
            "referral": ["referral", "word of mouth", "recommendation"],
            "partnership": ["partner", "affiliate", "collaboration"]
        }
        
        for channel, keywords in channel_keywords.items():
            if any(keyword in text_lower for keyword in keywords):
                channels.append(channel)
        
        return channels
    
    def _extract_competitors(self, text: str, structured: Dict[str, Any]) -> List[str]:
        """Extract competitor mentions"""
        if "competitors" in structured:
            competitors = structured["competitors"]
            if isinstance(competitors, str):
                return [c.strip() for c in competitors.split(",")]
            elif isinstance(competitors, list):
                return competitors
        
        # Simple extraction from text (would be enhanced in production)
        import re
        competitor_pattern = r'competitor(?:s)?\s+(?:like|such as|including)\s+([^.]+)'
        matches = re.findall(competitor_pattern, text.lower())
        
        competitors = []
        for match in matches:
            # Split by common separators
            names = re.split(r'[,;&]', match)
            competitors.extend([name.strip() for name in names if name.strip()])
        
        return competitors[:5]  # Limit to 5 competitors
    
    def _detect_geography(self, text: str) -> str:
        """Detect geographic focus"""
        text_lower = text.lower()
        
        if any(word in text_lower for word in ["global", "worldwide", "international"]):
            return "Global"
        elif any(word in text_lower for word in ["india", "indian", "domestic"]):
            return "India"
        elif any(word in text_lower for word in ["tier-1", "metro", "bangalore", "mumbai", "delhi"]):
            return "India (Tier-1)"
        elif any(word in text_lower for word in ["tier-2", "tier-3", "rural", "small town"]):
            return "India (Tier-2/3)"
        
        return "Unknown"
    
    def _extract_traction_info(self, text: str, structured: Dict[str, Any]) -> TractionMetrics:
        """Extract traction metrics"""
        import re
        
        # Extract user numbers
        user_pattern = r'(\d+(?:,\d+)*)\s*(?:users?|customers?|subscribers?)'
        user_matches = re.findall(user_pattern, text)
        
        users = None
        if user_matches:
            users = int(user_matches[0].replace(',', ''))
        elif "users" in structured:
            users = self._parse_int(structured["users"])
        
        # Extract revenue
        revenue_pattern = r'₹\s*(\d+(?:,\d+)*)\s*(?:revenue|sales|income)'
        revenue_matches = re.findall(revenue_pattern, text)
        
        revenue_monthly = None
        if revenue_matches:
            revenue_monthly = float(revenue_matches[0].replace(',', ''))
        elif "revenue_monthly" in structured:
            revenue_monthly = self._parse_float(structured["revenue_monthly"])
        
        return TractionMetrics(
            users=users,
            revenue_monthly=revenue_monthly
        )
    
    def _detect_constraints(self, text: str) -> List[str]:
        """Detect business constraints"""
        constraints = []
        text_lower = text.lower()
        
        constraint_keywords = {
            "regulatory": ["regulatory", "compliance", "approval", "license"],
            "ops_complexity": ["complex", "operational", "logistics", "supply chain"],
            "capital_intensity": ["capital", "investment", "funding", "expensive"]
        }
        
        for constraint, keywords in constraint_keywords.items():
            if any(keyword in text_lower for keyword in keywords):
                constraints.append(constraint)
        
        return constraints
    
    def _identify_unknowns(self, text: str, structured: Dict[str, Any]) -> List[str]:
        """Identify missing critical information"""
        unknowns = []
        
        # Check for missing key business elements
        text_lower = text.lower()
        
        # Revenue model
        if not any(word in text_lower for word in ["revenue", "monetize", "pricing", "pay"]):
            unknowns.append("Revenue model unclear")
        
        # Customer acquisition
        if not any(word in text_lower for word in ["customer", "acquisition", "marketing", "channel"]):
            unknowns.append("Customer acquisition strategy not specified")
        
        # Competition
        if not any(word in text_lower for word in ["competitor", "competition", "alternative"]):
            unknowns.append("Competitive landscape not addressed")
        
        # Traction
        if not any(word in text_lower for word in ["user", "customer", "revenue", "growth"]):
            unknowns.append("Traction metrics not provided")
        
        return unknowns
    
    def _extract_ask_amount(self, text: str, structured: Dict[str, Any]) -> Optional[float]:
        """Extract funding ask amount"""
        if "ask_amount" in structured:
            return self._parse_float(structured["ask_amount"])
        
        import re
        # Look for funding ask patterns
        ask_patterns = [
            r'raising\s+₹\s*(\d+(?:,\d+)*)',
            r'looking\s+for\s+₹\s*(\d+(?:,\d+)*)',
            r'need\s+₹\s*(\d+(?:,\d+)*)'
        ]
        
        for pattern in ask_patterns:
            matches = re.findall(pattern, text.lower())
            if matches:
                return float(matches[0].replace(',', ''))
        
        return None
    
    def _extract_ask_equity(self, text: str, structured: Dict[str, Any]) -> Optional[float]:
        """Extract equity ask percentage"""
        if "ask_equity" in structured:
            return self._parse_float(structured["ask_equity"])
        
        import re
        # Look for equity ask patterns
        equity_pattern = r'for\s+(\d+(?:\.\d+)?)%\s*equity'
        matches = re.findall(equity_pattern, text.lower())
        
        if matches:
            return float(matches[0])
        
        return None
    
    def _create_fallback_pitch_brief(self, original_pitch: str) -> PitchBrief:
        """Create minimal fallback pitch brief if all else fails"""
        return PitchBrief(
            idea=original_pitch[:500],
            category=BusinessCategory.OTHER,
            customer_type=CustomerType.UNKNOWN,
            unknowns=["Insufficient information for detailed analysis"]
        )

__all__ = ["PitchCanonicalizerNode"]
