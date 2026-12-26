from unittest import TestCase
from unittest.mock import patch

from provider_limits import ProviderLimits, claude_limits, gemini_limits, window


class ProviderLimitTests(TestCase):
    def test_separate_subscriptions(self):
        def group(name,left):
            return dict(name=name,buckets=[dict(window="weekly",remaining_fraction=left)])
        data={"command":{"data":{"groups":[group("Gemini Models",.86),group("Claude and GPT models",1)]}}}
        self.assertEqual(gemini_limits(data,100)["windows"],{"10080":{"used":14,"reset":None}})

    def test_claude_cache_account_and_expiry(self):
        data=dict(oauthAccount=dict(accountUuid="one"),
                  cachedUsageUtilization=dict(accountUuid="one",fetchedAtMs=100000,
                    utilization=dict(seven_day=dict(utilization=31,utilization_precise=30.1,
                        resets_at="1970-01-01T00:05:00Z"))))
        result=claude_limits(data,105)
        self.assertEqual(result,{"at":100,"windows":{"10080":{"used":30.1,"reset":300}}})
        self.assertFalse(claude_limits(data,300)["windows"])
        data["oauthAccount"]["accountUuid"]="two"
        self.assertEqual(claude_limits(data,105),{})

    def test_failed_refresh_expires(self):
        q=ProviderLimits()
        q.next_check=1000
        q.latest["Claude"]={"at":100,"windows":{"10080":{"used":42,"reset":200}}}
        with patch("provider_limits.read_gemini",side_effect=OSError),patch("provider_limits.read_claude",side_effect=OSError):
            q.refresh()
        self.assertTrue(q.snapshot(150)["Claude"]["failed"])
        self.assertFalse(q.snapshot(201)["Claude"]["windows"])
        self.assertIsNone(window(102,None,100))
        self.assertIsNone(window(12,"invalid",100))
