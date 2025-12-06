"""
PDF generator for AI Shark Tank evaluation reports.
Creates professional PDF reports from HTML templates.
"""

import os
import logging
from pathlib import Path
from typing import Dict, Any, Optional
from datetime import datetime
import tempfile

try:
    from weasyprint import HTML, CSS
    WEASYPRINT_AVAILABLE = True
except ImportError:
    WEASYPRINT_AVAILABLE = False
    logging.warning("WeasyPrint not available, falling back to basic HTML export")

try:
    from jinja2 import Environment, FileSystemLoader
    JINJA2_AVAILABLE = True
except ImportError:
    JINJA2_AVAILABLE = False
    logging.error("Jinja2 not available - PDF generation requires Jinja2")

from app.theme import SHARK_INFO, SHARK_COLORS

logger = logging.getLogger(__name__)

class PDFGenerator:
    """
    PDF generator for Shark Tank evaluation reports.
    
    Uses WeasyPrint for HTML to PDF conversion with professional styling.
    Falls back to HTML export if WeasyPrint is not available.
    """
    
    def __init__(self, template_dir: Optional[str] = None):
        self.template_dir = Path(template_dir) if template_dir else Path(__file__).parent / "templates"
        
        if not JINJA2_AVAILABLE:
            raise ImportError("Jinja2 is required for PDF generation")
        
        # Setup Jinja2 environment
        self.jinja_env = Environment(
            loader=FileSystemLoader(str(self.template_dir)),
            autoescape=True
        )
        
        # Add custom filters
        self.jinja_env.filters['format_currency'] = self._format_currency
        self.jinja_env.filters['shark_name'] = self._get_shark_name
    
    def generate_report(
        self, 
        pipeline_result: Dict[str, Any],
        output_path: Optional[str] = None,
        format: str = "pdf"
    ) -> str:
        """
        Generate evaluation report in specified format.
        
        Args:
            pipeline_result: Complete pipeline result data
            output_path: Output file path (auto-generated if None)
            format: Output format ("pdf" or "html")
            
        Returns:
            Path to generated report file
        """
        
        try:
            # Generate output path if not provided
            if not output_path:
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                filename = f"shark_tank_report_{timestamp}.{format}"
                output_path = str(Path.cwd() / filename)
            
            # Prepare template data
            template_data = self._prepare_template_data(pipeline_result)
            
            # Render HTML
            html_content = self._render_template(template_data)
            
            if format.lower() == "pdf" and WEASYPRINT_AVAILABLE:
                # Generate PDF using WeasyPrint
                self._generate_pdf(html_content, output_path)
            else:
                # Save as HTML
                if format.lower() == "pdf":
                    logger.warning("PDF generation not available, saving as HTML instead")
                    output_path = output_path.replace('.pdf', '.html')
                
                self._save_html(html_content, output_path)
            
            logger.info(f"Report generated successfully: {output_path}")
            return output_path
            
        except Exception as e:
            error_msg = f"Report generation failed: {str(e)}"
            logger.error(error_msg)
            raise RuntimeError(error_msg)
    
    def _prepare_template_data(self, pipeline_result: Dict[str, Any]) -> Dict[str, Any]:
        """Prepare data for template rendering"""
        
        # Extract main components
        pitch_brief = pipeline_result.get('pitch_brief', {})
        transcript = pipeline_result.get('transcript', {})
        offers = pipeline_result.get('offers', [])
        deal_summary = pipeline_result.get('deal_summary', {})
        scores = pipeline_result.get('scores', {})
        
        # Format evaluation mode
        evaluation_mode = "Unknown"
        if pitch_brief:
            # Try to determine mode from transcript or other indicators
            evaluation_mode = "Serious"  # Default
        
        # Prepare shark panel data
        shark_panel = {}
        participating_sharks = set()
        
        # Find participating sharks from offers
        for offer in offers:
            shark_id = offer.get('shark_id')
            if shark_id and shark_id in SHARK_INFO:
                participating_sharks.add(shark_id)
        
        # Include all sharks if none found in offers
        if not participating_sharks:
            participating_sharks = set(SHARK_INFO.keys())
        
        for shark_id in participating_sharks:
            if shark_id in SHARK_INFO:
                shark_panel[shark_id] = SHARK_INFO[shark_id]
        
        # Format transcript entries
        formatted_transcript = transcript.copy()
        if 'entries' in formatted_transcript:
            for entry in formatted_transcript['entries']:
                # Ensure metadata exists
                if 'metadata' not in entry:
                    entry['metadata'] = {}
                
                # Clean content for HTML rendering
                if 'content' in entry:
                    entry['content'] = self._clean_html_content(entry['content'])
        
        # Calculate evaluation duration
        evaluation_duration = pipeline_result.get('total_duration', 0)
        
        template_data = {
            'report_date': datetime.now().strftime("%B %d, %Y at %I:%M %p"),
            'evaluation_mode': evaluation_mode,
            'evaluation_duration': f"{evaluation_duration:.1f}",
            'pitch_brief': pitch_brief,
            'transcript': formatted_transcript,
            'offers': offers,
            'deal_summary': deal_summary,
            'scores': scores,
            'shark_panel': shark_panel,
            'shark_colors': SHARK_COLORS,
            'errors': pipeline_result.get('errors', [])
        }
        
        return template_data
    
    def _render_template(self, template_data: Dict[str, Any]) -> str:
        """Render HTML template with data"""
        
        try:
            template = self.jinja_env.get_template('report_template.html')
            html_content = template.render(**template_data)
            return html_content
            
        except Exception as e:
            logger.error(f"Template rendering failed: {e}")
            # Generate fallback HTML
            return self._generate_fallback_html(template_data)
    
    def _generate_pdf(self, html_content: str, output_path: str) -> None:
        """Generate PDF using WeasyPrint"""
        
        try:
            # Create HTML document
            html_doc = HTML(string=html_content, base_url=str(self.template_dir))
            
            # Render to PDF
            html_doc.write_pdf(output_path)
            
        except Exception as e:
            logger.error(f"PDF generation with WeasyPrint failed: {e}")
            # Fallback to HTML
            html_path = output_path.replace('.pdf', '.html')
            self._save_html(html_content, html_path)
            raise RuntimeError(f"PDF generation failed, saved as HTML: {html_path}")
    
    def _save_html(self, html_content: str, output_path: str) -> None:
        """Save HTML content to file"""
        
        try:
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write(html_content)
                
        except Exception as e:
            logger.error(f"HTML saving failed: {e}")
            raise
    
    def _generate_fallback_html(self, template_data: Dict[str, Any]) -> str:
        """Generate basic fallback HTML if template rendering fails"""
        
        pitch_brief = template_data.get('pitch_brief', {})
        offers = template_data.get('offers', [])
        scores = template_data.get('scores', {})
        
        html_content = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <title>AI Shark Tank Report</title>
            <style>
                body {{ font-family: Arial, sans-serif; margin: 40px; line-height: 1.6; }}
                .header {{ text-align: center; border-bottom: 2px solid #333; padding-bottom: 20px; }}
                .section {{ margin: 30px 0; }}
                .offer {{ background: #f5f5f5; padding: 15px; margin: 10px 0; border-radius: 8px; }}
                .score {{ display: inline-block; margin: 10px; padding: 15px; background: #e8f4f8; border-radius: 8px; }}
            </style>
        </head>
        <body>
            <div class="header">
                <h1>🦈 AI Shark Tank Evaluation Report</h1>
                <p>Generated on {template_data.get('report_date', 'Unknown Date')}</p>
            </div>
            
            <div class="section">
                <h2>Business Idea</h2>
                <p>{pitch_brief.get('idea', 'No description available')}</p>
            </div>
            
            <div class="section">
                <h2>Investment Offers</h2>
                {self._format_offers_html(offers)}
            </div>
            
            <div class="section">
                <h2>Evaluation Scores</h2>
                {self._format_scores_html(scores)}
            </div>
            
            <div class="section">
                <p><em>This is a simplified report due to template rendering issues.</em></p>
            </div>
        </body>
        </html>
        """
        
        return html_content
    
    def _format_offers_html(self, offers: list) -> str:
        """Format offers for fallback HTML"""
        
        if not offers:
            return "<p>No offers available</p>"
        
        html_parts = []
        for offer in offers:
            shark_id = offer.get('shark_id', 'Unknown')
            decision = offer.get('decision', 'out')
            
            if decision == 'invest':
                amount = offer.get('amount_inr', 0)
                equity = offer.get('equity_percentage', 0)
                html_parts.append(f"""
                <div class="offer">
                    <strong>{shark_id.title()}:</strong> INVEST - 
                    ₹{amount:,.0f} for {equity:.1f}% equity
                </div>
                """)
            else:
                html_parts.append(f"""
                <div class="offer">
                    <strong>{shark_id.title()}:</strong> OUT
                </div>
                """)
        
        return "".join(html_parts)
    
    def _format_scores_html(self, scores: dict) -> str:
        """Format scores for fallback HTML"""
        
        if not scores:
            return "<p>No scores available</p>"
        
        score_categories = ['scalability', 'profitability', 'market_fit', 'brand_potential']
        html_parts = []
        
        for category in score_categories:
            score = scores.get(category, 0)
            html_parts.append(f"""
            <div class="score">
                <strong>{category.replace('_', ' ').title()}:</strong> {score}/10
            </div>
            """)
        
        overall = scores.get('overall_score', 0)
        confidence = scores.get('confidence', 0)
        html_parts.append(f"""
        <div class="score">
            <strong>Overall:</strong> {overall:.1f}/10 ({confidence:.0%} confidence)
        </div>
        """)
        
        return "".join(html_parts)
    
    def _clean_html_content(self, content: str) -> str:
        """Clean content for HTML rendering"""
        
        # Replace newlines with HTML breaks for proper rendering
        content = content.replace('\n', '<br>')
        
        # Escape any problematic characters if needed
        # (Jinja2 autoescape should handle most cases)
        
        return content
    
    def _format_currency(self, amount: float) -> str:
        """Format currency for template filter"""
        
        if amount >= 10_000_000:  # 1 Crore
            return f"₹{amount/10_000_000:.1f}Cr"
        elif amount >= 100_000:  # 1 Lakh
            return f"₹{amount/100_000:.1f}L"
        else:
            return f"₹{amount:,.0f}"
    
    def _get_shark_name(self, shark_id: str) -> str:
        """Get shark display name for template filter"""
        
        shark_info = SHARK_INFO.get(shark_id, {})
        return shark_info.get('name', shark_id.title())

# Convenience functions
def generate_pdf_report(
    pipeline_result: Dict[str, Any],
    output_path: Optional[str] = None
) -> str:
    """
    Generate PDF report from pipeline result.
    
    Args:
        pipeline_result: Complete pipeline result
        output_path: Optional output path
        
    Returns:
        Path to generated PDF file
    """
    
    generator = PDFGenerator()
    return generator.generate_report(pipeline_result, output_path, "pdf")

def generate_html_report(
    pipeline_result: Dict[str, Any],
    output_path: Optional[str] = None
) -> str:
    """
    Generate HTML report from pipeline result.
    
    Args:
        pipeline_result: Complete pipeline result
        output_path: Optional output path
        
    Returns:
        Path to generated HTML file
    """
    
    generator = PDFGenerator()
    return generator.generate_report(pipeline_result, output_path, "html")

# Check system capabilities
def check_pdf_capabilities() -> Dict[str, bool]:
    """Check what PDF generation capabilities are available"""
    
    return {
        "weasyprint": WEASYPRINT_AVAILABLE,
        "jinja2": JINJA2_AVAILABLE,
        "pdf_generation": WEASYPRINT_AVAILABLE and JINJA2_AVAILABLE,
        "html_export": JINJA2_AVAILABLE
    }

__all__ = [
    "PDFGenerator",
    "generate_pdf_report", 
    "generate_html_report",
    "check_pdf_capabilities"
]
