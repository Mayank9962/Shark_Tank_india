"""
Local mock LLM client for testing and offline development.
Provides deterministic responses for testing the AI Shark Tank system.
"""

import json
import time
import random
import logging
from typing import Dict, List, Optional, Any
from pydantic import BaseModel

logger = logging.getLogger(__name__)

class MockChatMessage(BaseModel):
    """Mock chat message structure"""
    role: str
    content: str

class MockChatResponse(BaseModel):
    """Mock chat completion response"""
    content: str
    model: str = "mock-deepseek-chat"
    usage: Dict[str, int]
    finish_reason: str = "stop"
    response_time: float

class LocalMockClient:
    """
    Local mock LLM client for testing and development.
    
    Provides deterministic, realistic responses for each Shark persona
    without requiring API keys or internet connection.
    """
    
    def __init__(self, deterministic: bool = True, response_delay: float = 1.0):
        """
        Initialize mock client.
        
        Args:
            deterministic: If True, always return same response for same input
            response_delay: Simulated response time in seconds
        """
        self.deterministic = deterministic
        self.response_delay = response_delay
        self.response_cache = {}
        
        # Load mock responses
        self.shark_responses = self._load_mock_responses()
        
    def _load_mock_responses(self) -> Dict[str, Dict[str, List[str]]]:
        """Load predefined responses for each shark and round type"""
        return {
            "aman": {
                "initial": [
                    "Brand positioning looks interesting. Need to understand distribution strategy and customer acquisition costs better. Two risks I see: high CAC without strong brand recall, and dependency on paid marketing. Opportunities: viral potential through influencer partnerships, and mass market appeal if pricing is right.",
                    "The marketing angle has potential but unit economics need clarity. Risks: customer acquisition scalability, brand differentiation in crowded market. Opportunities: community building potential, direct-to-consumer advantages."
                ],
                "interrogation": [
                    "What's your customer acquisition cost across different channels? How are you building organic growth? Assumption: CAC around ₹500-800 for D2C brands in this category.",
                    "Show me repeat purchase rates and brand recall metrics. What's your influencer vs paid media mix? Assumption: 20-30% repeat rate for new D2C brands."
                ],
                "cross_talk": [
                    "Peyush makes a good point about operations, but brand building can't wait for perfect systems. Strong brand creates customer loyalty that forgives operational hiccups initially.",
                    "I agree with Vineeta on customer retention importance. Brand and customer experience go hand in hand - you can't fake either one."
                ],
                "offer": [
                    "I'm investing ₹50L for 6% equity (₹8.3Cr valuation). This assumes you hit 25% repeat rates and keep CAC under ₹600. I'll help with brand building and influencer strategy.",
                    "Offering ₹30L for 4% equity (₹7.5Cr valuation). Condition: monthly brand health metrics and marketing ROI tracking. Let's build this brand right."
                ]
            },
            "peyush": {
                "initial": [
                    "Customer obsession is evident but operational scalability needs work. Risks: fulfillment complexity, customer service at scale. Opportunities: technology-enabled customer experience, sustainable unit economics.",
                    "Good customer focus but unit economics unclear. Risks: operational complexity, quality control at scale. Opportunities: customer lifetime value optimization, systematic approach to growth."
                ],
                "interrogation": [
                    "What's your customer acquisition cost payback period? How do you maintain quality during scaling? Assumption: 8-12 month payback for sustainable growth.",
                    "Show me customer retention cohorts and NPS scores. What's your operational leverage plan? Assumption: 60-70% gross margins for sustainable D2C."
                ],
                "cross_talk": [
                    "Aman, brand is important but without solid operations, customer experience suffers. Brand promise vs delivery gap kills businesses.",
                    "Vineeta is right about customer love, but that love needs to be supported by consistent delivery and service quality."
                ],
                "offer": [
                    "I'll invest ₹75L for 8% equity (₹9.4Cr valuation) if you can show customer retention above 60% and clear path to positive unit economics within 12 months.",
                    "Offering ₹1Cr for 10% equity (₹10Cr valuation). Focus on operational excellence and customer experience metrics. Let's build this sustainably."
                ]
            },
            "namita": {
                "initial": [
                    "Safety and compliance considerations are important here. Risks: regulatory requirements, quality control standards. Opportunities: health-conscious consumer trends, evidence-based positioning.",
                    "Regulatory pathway needs clarity. Risks: compliance costs, safety protocols. Opportunities: growing health awareness, sustainable practices appeal."
                ],
                "interrogation": [
                    "What certifications and safety testing have you completed? Any regulatory approvals needed? Assumption: 6-12 months for basic certifications.",
                    "Show me clinical evidence or safety data. What's your quality control process? Assumption: 15-20% additional costs for compliance."
                ],
                "cross_talk": [
                    "While others focus on growth, we can't compromise on safety and compliance. Customer trust is built on product integrity.",
                    "Peyush is right about quality, but it extends beyond operations to product safety and regulatory compliance."
                ],
                "offer": [
                    "I'm investing ₹40L for 5% equity (₹8Cr valuation) contingent on complete regulatory compliance and safety documentation.",
                    "Offering ₹25L for 3% equity (₹8.3Cr valuation). Mandatory conditions: safety certifications and compliance roadmap."
                ]
            },
            "vineeta": {
                "initial": [
                    "Product-market fit signals look promising. Risks: customer retention, competitive differentiation. Opportunities: community building, authentic brand storytelling.",
                    "Customer behavior data would be more convincing than projections. Risks: repeat purchase sustainability, brand positioning clarity. Opportunities: customer advocacy, organic growth."
                ],
                "interrogation": [
                    "What's your actual repeat purchase rate? How do customers discover and choose you? Assumption: 30-40% repeat rate for strong product-market fit.",
                    "Show me genuine customer testimonials and usage patterns. What makes you different? Assumption: 20-25% month-over-month growth for good PMF."
                ],
                "cross_talk": [
                    "Aman talks about brand, but brand without customer love is just expensive marketing. Focus on product-market fit first.",
                    "I agree with Namita on quality, but customers define quality through their repeat behavior, not just certifications."
                ],
                "offer": [
                    "I'll invest ₹35L for 4% equity (₹8.75Cr valuation) if you can demonstrate 35%+ repeat rates and clear customer love signals.",
                    "Offering ₹45L for 5% equity (₹9Cr valuation). Must show strong product-market fit metrics and customer retention."
                ]
            },
            "anupam": {
                "initial": [
                    "Platform potential is limited without network effects. Risks: linear growth model, competitive replication. Opportunities: if network effects emerge, winner-take-all market dynamics.",
                    "This looks more like a linear business than a platform. Risks: scalability constraints, lack of defensibility. Opportunities: data network effects, platform pivot potential."
                ],
                "interrogation": [
                    "Where are the network effects in this model? How does user growth create more value? Assumption: linear business model without platform dynamics.",
                    "What's your viral coefficient and organic growth rate? Any platform economics emerging? Assumption: Traditional business metrics apply here."
                ],
                "cross_talk": [
                    "While others see brand and operations challenges, I'm looking for platform scalability. This doesn't have strong network effects yet.",
                    "Peyush mentions operations, but real scalability comes from network effects and platform dynamics, not just operational efficiency."
                ],
                "offer": [
                    "I'm out. Without clear network effects or platform dynamics, this is a good business but not a venture-scale opportunity for me.",
                    "I'll consider ₹60L for 8% equity (₹7.5Cr valuation) only if you can pivot toward platform model with network effects."
                ]
            },
            "ashneer": {
                "initial": [
                    "Unit economics don't add up. Risks: burn rate without profitability path, competitive pricing pressure. Opportunities: if you can achieve profitability, defensible position.",
                    "Path to profitability unclear. Risks: high burn rate, weak competitive moat. Opportunities: market timing could work if execution improves dramatically."
                ],
                "interrogation": [
                    "Profitability timeline realistic hai ya bas investor ko impress karne ke liye? What's your cash runway? Assumption: Current burn rate unsustainable.",
                    "Competition mein kaise tikoge? What's your pricing power? Assumption: Price-sensitive market with low switching costs."
                ],
                "cross_talk": [
                    "Sabko brand aur customer love chahiye, but paisa kahan se aayega? Unit economics fix karo pehle.",
                    "Peyush, operations important hai but profitability more important. Without money, no operations."
                ],
                "offer": [
                    "I'm out. Profitability path unclear and burn rate too high. Come back when unit economics are positive.",
                    "Only ₹25L for 8% equity (₹3.1Cr valuation) if you can show positive unit economics within 6 months. High risk, high dilution."
                ]
            }
        }
    
    def _generate_mock_response(self, shark_id: str, round_type: str, context: str = "") -> str:
        """Generate appropriate mock response for shark and round"""
        if shark_id in self.shark_responses and round_type in self.shark_responses[shark_id]:
            responses = self.shark_responses[shark_id][round_type]
            
            if self.deterministic:
                # Use hash of context to deterministically pick response
                response_idx = hash(context) % len(responses)
            else:
                response_idx = random.randint(0, len(responses) - 1)
                
            return responses[response_idx]
        
        # Fallback generic response
        return f"[Mock {shark_id}] This is a placeholder response for {round_type} round. In a real system, this would be a detailed evaluation of the business idea."
    
    def _extract_shark_and_round(self, messages: List[MockChatMessage]) -> tuple[str, str]:
        """Extract shark ID and round type from messages"""
        content = " ".join([msg.content for msg in messages]).lower()
        
        # Detect shark
        shark_id = "unknown"
        for shark in ["aman", "peyush", "namita", "vineeta", "anupam", "ashneer"]:
            if shark in content:
                shark_id = shark
                break
        
        # Detect round type
        round_type = "initial"
        if "interrogation" in content or "question" in content:
            round_type = "interrogation"
        elif "cross-talk" in content or "other shark" in content:
            round_type = "cross_talk"
        elif "offer" in content or "invest" in content:
            round_type = "offer"
            
        return shark_id, round_type
    
    def chat_completion(
        self,
        messages: List[MockChatMessage],
        temperature: float = 0.8,
        max_tokens: int = 2000,
        top_p: float = 0.9,
        stream: bool = False
    ) -> MockChatResponse:
        """
        Mock chat completion that returns realistic responses.
        
        Args:
            messages: List of chat messages
            temperature: Ignored in mock
            max_tokens: Ignored in mock
            top_p: Ignored in mock
            stream: Ignored in mock
            
        Returns:
            MockChatResponse with appropriate content
        """
        start_time = time.time()
        
        # Simulate processing delay
        if self.response_delay > 0:
            time.sleep(self.response_delay)
        
        # Analyze messages to determine appropriate response
        context = " ".join([msg.content for msg in messages])
        cache_key = hash(context) if self.deterministic else None
        
        if cache_key and cache_key in self.response_cache:
            content = self.response_cache[cache_key]
        else:
            shark_id, round_type = self._extract_shark_and_round(messages)
            content = self._generate_mock_response(shark_id, round_type, context)
            
            if cache_key:
                self.response_cache[cache_key] = content
        
        response_time = time.time() - start_time
        
        # Generate realistic token usage
        token_count = len(content.split()) * 1.3  # Rough approximation
        
        return MockChatResponse(
            content=content,
            usage={
                "prompt_tokens": int(len(context.split()) * 1.3),
                "completion_tokens": int(token_count),
                "total_tokens": int(len(context.split()) * 1.3 + token_count)
            },
            response_time=response_time
        )
    
    def chat(
        self, 
        prompt_blocks: List[Dict[str, str]], 
        model_id: Optional[str] = None,
        temperature: float = 0.8, 
        max_tokens: int = 2000,
        top_p: float = 0.9
    ) -> Dict[str, Any]:
        """
        Mock chat interface compatible with orchestrator expectations.
        
        Args:
            prompt_blocks: List of {"role": "system/user/assistant", "content": "..."}
            model_id: Ignored in mock
            temperature: Ignored in mock
            max_tokens: Ignored in mock
            top_p: Ignored in mock
            
        Returns:
            Dict with response content and metadata
        """
        # Convert to mock messages
        messages = [
            MockChatMessage(role=block["role"], content=block["content"]) 
            for block in prompt_blocks
        ]
        
        try:
            response = self.chat_completion(messages)
            
            return {
                "content": response.content,
                "model": response.model,
                "usage": response.usage,
                "finish_reason": response.finish_reason,
                "response_time": response.response_time,
                "success": True,
                "mock": True
            }
            
        except Exception as e:
            logger.error(f"Mock chat completion failed: {e}")
            return {
                "content": f"Mock Error: {str(e)}",
                "model": "mock-deepseek-chat",
                "usage": {"total_tokens": 0},
                "finish_reason": "error",
                "response_time": 0.0,
                "success": False,
                "error": str(e),
                "mock": True
            }
    
    def test_connection(self) -> bool:
        """Always returns True for mock client"""
        return True
    
    def get_available_models(self) -> List[str]:
        """Returns mock model list"""
        return ["mock-deepseek-chat", "mock-gpt-4", "mock-claude-3"]

# Predefined test scenarios
MOCK_SCENARIOS = {
    "d2c_skincare": {
        "pitch": "AI-powered personalized skincare subscription service with ₹999/month pricing targeting urban millennials",
        "expected_sharks": ["aman", "vineeta", "namita"],
        "expected_offers": 2,
        "expected_joint_deals": 1
    },
    "b2b_saas": {
        "pitch": "WhatsApp-based inventory management for small retailers with ₹2000/month subscription",
        "expected_sharks": ["peyush", "anupam", "ashneer"],
        "expected_offers": 2,
        "expected_joint_deals": 0
    },
    "fintech_app": {
        "pitch": "Digital lending platform for gig workers with AI credit scoring",
        "expected_sharks": ["ashneer", "anupam"],
        "expected_offers": 1,
        "expected_joint_deals": 0
    }
}

# Global mock client instance
_mock_client_instance: Optional[LocalMockClient] = None

def get_mock_client(deterministic: bool = True, response_delay: float = 0.5) -> LocalMockClient:
    """
    Get or create global mock client instance.
    
    Args:
        deterministic: Whether to use deterministic responses
        response_delay: Simulated response delay
        
    Returns:
        LocalMockClient instance
    """
    global _mock_client_instance
    
    if _mock_client_instance is None:
        _mock_client_instance = LocalMockClient(deterministic=deterministic, response_delay=response_delay)
    
    return _mock_client_instance

# Example usage and testing
if __name__ == "__main__":
    import logging
    logging.basicConfig(level=logging.INFO)
    
    # Test the mock client
    client = get_mock_client(deterministic=True, response_delay=0.1)
    
    # Test different scenarios
    for scenario_name, scenario in MOCK_SCENARIOS.items():
        print(f"\n🧪 Testing scenario: {scenario_name}")
        print(f"Pitch: {scenario['pitch']}")
        
        # Test different rounds for each expected shark
        for shark_id in scenario["expected_sharks"]:
            for round_type in ["initial", "interrogation", "offer"]:
                messages = [
                    {"role": "system", "content": f"You are {shark_id} evaluating this business idea."},
                    {"role": "user", "content": f"{round_type}: {scenario['pitch']}"}
                ]
                
                response = client.chat(messages)
                print(f"\n{shark_id.upper()} ({round_type}): {response['content'][:100]}...")
    
    print("\n✅ Mock client testing completed")
