🎯 Overview

AI Startup Pitch Simulator evaluates business ideas using AI-powered investor personas inspired by Shark Tank India. The system provides feedback, valuations, investment offers, and in-depth business analysis— all generated intelligently.

✨ Highlights

🦈 Six AI investor personas with different styles and expertise

🎭 Two modes: Professional (Serious) and Entertainment (Roast)

📊 Financial analysis including valuation and unit economics

💰 Realistic offers with fair terms and conditions

📄 PDF reports for complete evaluations

🚀 CI/CD ready with tests and deployment scripts

🚀 Getting Started
1. Clone & Setup
git clone https://github.com/your-username/ai-pitch-sim.git
cd ai-pitch-sim
python scripts/setup_dev.py

2. Add API Key
cp .env.example .env
OPENROUTER_API_KEY=your_api_key_here

3. Run Application
source venv/bin/activate
streamlit run app/main.py

Demo Mode
streamlit run app/main.py -- --demo

🏗️ Architecture
UI (Streamlit)
      ↓
Orchestrator → LangGraph Pipeline → Shark Nodes → Results
      ↓
PDF Export


Main components:

Pipeline Orchestrator

Investor Agent Nodes

Valuation & Scoring Engines

Safety Filters

Streamlit UI

🦈 Investor Personas
Shark	Strength	Focus	Style
Aman	Branding	D2C	Energetic
Peyush	Ops & CX	Scale	Practical
Namita	Health	Wellness	Professional
Vineeta	Consumer	PMF	Analytical
Anupam	Tech	Platforms	Strategic
Ashneer	Finance	Profitability	Direct
📊 Evaluation Flow

Initial Opinions

Focused Questions

Shark Cross-Talk

Offer Decisions

Deal Recommendation

📁 Project Layout
core/         - Logic & pipeline
agents/       - Investor personas
app/          - Streamlit UI
output/       - PDF templates
scripts/      - Setup tools
tests/        - Unit & integration tests

🔧 Developer Setup
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt


Run tests:

python scripts/run_tests.py --all


Formatting, linting, type checks:

black .
flake8 .
mypy core/ adapters/

🔒 Safety

Input sanitization

Output filters

No permanent data storage

API keys remain local

🤝 Contributing

Fork

Create a branch

Add features / fix bugs

Submit a PR

Areas to improve: personas, UI, valuation, tests, docs.

📞 Support

Issues: GitHub Issues

Discussions: GitHub Discussions

Contact: your-email@example.com

🔮 Roadmap (Upcoming)

Multi-language interface

Audio/video pitch support

Custom investor creation

Advanced scoring algorithms
