"""
اختبار تحليل AI للأحداث
"""

import sys
import os
from datetime import datetime

# إضافة مجلد المشروع للمسار
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.ai.services import get_ai_service
from core.storage.models import Event, Document

def test_ai_event_analysis():
    """اختبار تحليل AI للحدث"""
    print("🧪 اختبار تحليل AI للأحداث")
    print("=" * 50)
    
    # إنشاء حدث تجريبي
    test_event = Event(
        id="test-event-001",
        title="عملية عسكرية في شمال سوريا",
        description="بدأت القوات المسلحة عملية عسكرية واسعة ضد الجماعات المتطرفة في المناطق الشمالية",
        category="military",
        entities=["الجيش السوري", "داعش", "المناطق الشمالية"],
        documents=["doc1", "doc2"],
        first_seen=datetime.now(),
        last_updated=datetime.now(),
        trend_score=75.0,
        metadata={"event_score": 65.5}
    )
    
    # إنشاء مستندات تجريبية
    test_documents = [
        Document(
            id="doc1",
            title="تقرير عسكري",
            content="أفادت مصادر عسكرية أن العملية تهدف لتحرير المناطق المحتلة",
            source="military_news",
            source_url="https://example.com/1",
            published_at=datetime.now(),
            language="ar"
        ),
        Document(
            id="doc2", 
            title="تحليل سياسي",
            content="العملية تأتي في إطار مكافحة الإرهاب والحفاظ على السيادة الوطنية",
            source="political_analysis",
            source_url="https://example.com/2",
            published_at=datetime.now(),
            language="ar"
        )
    ]
    
    try:
        # استدعاء خدمة AI
        ai_service = get_ai_service()
        
        print("🔍 بدء تحليل الحدث...")
        result = ai_service.analyze_event(
            event=test_event,
            all_documents=test_documents,
            source_type="event",
            source_id="test-event-001",
            language="ar"
        )
        
        # التحقق من النتائج
        assert "event_id" in result
        assert "importance_analysis" in result
        assert "event_summary" in result
        assert "confidence" in result
        assert "execution_time" in result
        assert "explanation" in result
        
        # التحقق من importance_analysis
        imp_analysis = result["importance_analysis"]
        assert "importance_score" in imp_analysis
        assert "factors" in imp_analysis
        assert "impacts" in imp_analysis
        assert "confidence" in imp_analysis
        assert "analysis" in imp_analysis
        
        # طباعة النتائج
        print("✅ نجح التحليل!")
        print(f"🎯 أهمية الحدث: {imp_analysis['importance_score']}/100")
        print(f"📊 مستوى الثقة: {imp_analysis['confidence']}/100")
        print(f"⏱️ زمن التنفيذ: {result['execution_time']:.2f} ثانية")
        print("\n📝 العوامل المؤثرة:")
        for factor in imp_analysis['factors'][:3]:
            print(f"   • {factor}")
        print("\n📋 ملخص الحدث:")
        print(result['event_summary'][:200] + "...")
        print("\n🔍 التفسير الشامل:")
        explanation = result['explanation']
        print(f"   📖 لماذا مهم: {explanation.get('why_important', 'غير متوفر')[:100]}...")
        print(f"   🤖 عوامل AI: {', '.join(explanation.get('ai_factors', [])[:3])}")
        print(f"   📊 عوامل رقمية: {', '.join(explanation.get('numeric_factors', [])[:3])}")
        print(f"   📈 تفصيل النقاط: {explanation.get('event_score_breakdown', {})}")
        
        assert True
        
    except Exception as e:
        raise AssertionError(f"❌ فشل الاختبار: {str(e)}") from e

if __name__ == "__main__":
    success = test_ai_event_analysis()
    if success:
        print("\n🎉 تم الانتهاء من اختبار AI Event Analysis بنجاح!")
    else:
        print("\n⚠️ فشل في اختبار AI Event Analysis")