import os, tempfile
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
os.environ['KNOWLEDGE_DB']=str(Path(tempfile.gettempdir())/'ai_tech_consultant_test.db')
from app.core import init, classify, knowledge_answer
from app.inbox_agent import create_item, review, setup
from app.meeting_agents import generate_scope, compare_to_baseline

def setup_function():
    init(); setup()

def test_categories():
    assert classify('Please refund my payment')=='refund_cancellation'
    assert classify('The checkout is broken')=='troubleshooting'
    assert classify('Can I have a quote?')=='quote_request'

def test_unsupported_question_escalates():
    result=knowledge_answer('What is the undocumented feature configuration?')
    assert result['status']=='needs_human'
    assert result['needs_human'] is True

def test_inbox_review_and_audit():
    item=create_item('test-item-1','How do I update my website logo?')
    assert item['status']=='pending_review'
    result=review('test-item-1','approve',reviewer='QA')
    assert result['status']=='approved_simulated'
    assert result['delivery'].startswith('simulated')

def test_scope_pipeline_and_baseline_diff():
    baseline=[{'id':'REQ-001','description':'Add product filters'}]
    result=generate_scope('Client wants to add a category filter and improve mobile search.',baseline=baseline)
    assert result['proposal']['approval_required'] is True
    assert result['estimates']['totals']['likely_hours']>0
    assert 'potentially_out_of_scope' in result['changes']

def test_twenty_unchanged_approvals_are_only_eligibility_signal():
    last=None
    for i in range(20):
        item=create_item(f'auto-rule-{i}','How do I find the settings page?')
        last=review(item['id'],'approve',reviewer='QA')
    assert last['consecutive_unchanged'] >= 20
    assert last['autonomy_eligible'] is True
    # This remains eligibility only; the API never automatically sends email.
    assert last['delivery'].startswith('simulated')

def test_high_risk_category_never_becomes_autonomy_eligible():
    last=None
    for i in range(20):
        item=create_item(f'high-risk-{i}','Please refund my subscription immediately.')
        last=review(item['id'],'approve',reviewer='QA')
    assert last['consecutive_unchanged'] >= 20
    assert last['autonomy_eligible'] is False

def test_html_parser_preserves_article_image_context():
    from app.core import parse_html
    title, body, images = parse_html('<html><head><title>Guide</title></head><body><nav>Noise</nav><main><h1>Settings</h1><p>Open advanced settings.</p><img src="/screen.png" alt="Settings screen"></main></body></html>')
    assert title == 'Guide'
    assert 'Open advanced settings' in body
    assert 'Noise' not in body
    assert images[0]['alt'] == 'Settings screen'

def test_sitemap_parser_reads_urls_and_lastmod():
    from app.ingestion import _sitemap_entries
    xml='<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>https://support.example.com/a</loc><lastmod>2026-12-01</lastmod></url></urlset>'
    assert _sitemap_entries(xml)['https://support.example.com/a']=='2026-12-01'

def test_baseline_matching_flags_additions_and_removals():
    baseline=[{'id':'REQ-001','description':'Add category filters'}]
    current=[{'id':'REQ-001','description':'Add category and brand filters'},{'id':'REQ-002','description':'Add SMS notifications'}]
    changes=compare_to_baseline(current,baseline)
    assert changes['modified']
    assert changes['added']
    assert changes['potentially_out_of_scope']

def test_approved_review_is_idempotent():
    item=create_item('idempotent-review','How do I change a page setting?')
    first=review(item['id'],'approve',reviewer='QA')
    second=review(item['id'],'approve',reviewer='QA')
    assert first['status']=='approved_simulated'
    assert second['status']=='already_processed'

def test_meeting_c_compares_to_meeting_a_baseline():
    from app.meeting_agents import generate_scope
    root=Path(__file__).resolve().parents[1]
    meeting_a=(root/'data'/'meeting_A_website.txt').read_text(encoding='utf-8')
    meeting_c=(root/'data'/'meeting_C_followup.txt').read_text(encoding='utf-8')
    baseline=generate_scope(meeting_a,'website-search')['requirements']
    result=generate_scope(meeting_c,'website-search',baseline)
    assert len(result['changes']['added']) >= 1  # brand filter
    assert len(result['changes']['removed']) >= 1  # AI recommendations
    assert len(result['changes']['modified']) >= 1  # mobile behavior / release date
    assert result['changes']['potentially_out_of_scope']

def test_feedback_analysis_can_create_a_versioned_prompt_revision():
    from app.inbox_agent import feedback_analysis, activate_prompt_revision, get_prompt_config
    for i in range(3):
        item=create_item(f'feedback-{i}','How do I change a website setting?')
        review(item['id'],'edit_and_approve',final_reply='Here are the steps.',reviewer='QA',reason='Shorter answer')
    analysis=feedback_analysis('how_to')
    assert analysis['reviewed_count'] >= 3
    assert analysis['edit_rate'] is not None
    revision=activate_prompt_revision('how_to','Keep replies concise. State the answer first.','QA')
    assert revision['active'] is True
    assert get_prompt_config('how_to')['version']==revision['version']
