import pytest
import asyncio
from nlu.intent_classifier import IntentClassifier

@pytest.fixture
def classifier():
    return IntentClassifier()

@pytest.mark.asyncio
async def test_classify_greeting(classifier, sample_query_greeting):
    result = await classifier.classify_intent(sample_query_greeting)
    assert result["intent"] == "casual"
    assert result["confidence"] == 1.0 or result.get("cached", False) is True
    assert "answer" in result or "cached" in result

@pytest.mark.asyncio
async def test_classify_search(classifier, sample_query_search):
    result = await classifier.classify_intent(sample_query_search)
    assert result["intent"] in ["property_search", "casual"]
    assert 0.0 <= result["confidence"] <= 1.0

@pytest.mark.asyncio
async def test_classify_with_empty_text(classifier):
    with pytest.raises(ValueError):
        await classifier.classify_intent("")