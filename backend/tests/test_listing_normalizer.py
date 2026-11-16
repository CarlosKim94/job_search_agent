import unittest

from backend.app.listing_normalizer import normalize_and_deduplicate_listings


def listing(**updates):
    record = {
        "source": "Adzuna",
        "source_listing_id": "job-1",
        "original_url": "https://jobs.example/jobs/1",
        "title": "Senior Engineer",
        "company_name": None,
        "location": None,
        "published_at": None,
        "first_seen_at": "2026-01-02T10:00:00Z",
        "last_seen_at": "2026-01-02T10:00:00Z",
    }
    record.update(updates)
    return record


class ListingNormalizerTest(unittest.TestCase):
    def test_stable_source_and_id_merge_and_preserve_first_attribution(self):
        first = listing(company_name=None, location=None)
        second = listing(
            source="  ADZUNA ",
            source_listing_id="job-1",
            original_url="https://new.example/job/1",
            title="Changed title",
            company_name="Example Co",
            location="Amsterdam",
            published_at="2025-12-30T00:00:00Z",
            first_seen_at="2026-01-01T12:00:00+01:00",
            last_seen_at="2026-01-03T12:00:00+01:00",
        )

        result = normalize_and_deduplicate_listings([first, second])

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["source"], "Adzuna")
        self.assertEqual(result[0]["source_listing_id"], "job-1")
        self.assertEqual(result[0]["original_url"], first["original_url"])
        self.assertEqual(result[0]["title"], first["title"])
        self.assertEqual(result[0]["company_name"], "Example Co")
        self.assertEqual(result[0]["location"], "Amsterdam")
        self.assertEqual(result[0]["published_at"], "2025-12-30T00:00:00Z")
        self.assertEqual(result[0]["first_seen_at"], "2026-01-01T12:00:00+01:00")
        self.assertEqual(result[0]["last_seen_at"], "2026-01-03T12:00:00+01:00")

    def test_stable_ids_with_surrounding_whitespace_remain_distinct(self):
        exact = listing(source_listing_id="job-1")
        padded = listing(
            source_listing_id=" job-1 ",
            original_url="https://jobs.example/jobs/other",
        )

        result = normalize_and_deduplicate_listings([exact, padded])

        self.assertEqual(len(result), 2)
        self.assertEqual(result[0]["source_listing_id"], "job-1")
        self.assertEqual(result[1]["source_listing_id"], " job-1 ")

    def test_url_key_normalizes_host_port_tracking_fragment_query_and_slash(self):
        first = listing(
            source_listing_id=None,
            original_url="HTTPS://JOBS.EXAMPLE:443/jobs/1/?z=last&utm_source=x&a=first#part",
        )
        duplicate = listing(
            source_listing_id=" ",
            original_url="https://jobs.example/jobs/1?a=first&fbclid=track&z=last",
        )

        result = normalize_and_deduplicate_listings([first, duplicate])

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["original_url"], first["original_url"])

    def test_source_scoped_url_does_not_merge_between_sources(self):
        first = listing(source_listing_id=None)
        second = listing(source="Another source", source_listing_id=None)

        self.assertEqual(len(normalize_and_deduplicate_listings([first, second])), 2)

    def test_empty_path_and_root_slash_are_same_canonical_url(self):
        first = listing(source_listing_id=None, original_url="https://jobs.example")
        second = listing(source_listing_id=None, original_url="https://JOBS.EXAMPLE/")

        self.assertEqual(len(normalize_and_deduplicate_listings([first, second])), 1)

    def test_exact_text_fallback_collapses_whitespace_and_case_only(self):
        first = listing(
            source_listing_id=None,
            original_url=None,
            title=" Senior   Engineer ",
            company_name="Example   Co",
            location="Amsterdam  Center",
        )
        second = listing(
            source_listing_id="",
            original_url="not a usable url",
            title="senior engineer",
            company_name="example co",
            location="AMSTERDAM CENTER",
        )

        self.assertEqual(len(normalize_and_deduplicate_listings([first, second])), 1)

    def test_text_fallback_preserves_punctuation_and_does_not_overwrite_present_values(self):
        first = listing(
            source_listing_id=None,
            original_url=None,
            title="Senior Engineer",
            company_name="Example Co",
            location="Amsterdam",
            published_at="2026-01-01T00:00:00Z",
        )
        same_identity_later = listing(
            source_listing_id=None,
            original_url=None,
            title=" senior   engineer ",
            company_name="example co",
            location="AMSTERDAM",
            published_at="2026-01-02T00:00:00Z",
        )
        punctuation_differs = listing(
            source_listing_id=None,
            original_url=None,
            title="Senior Engineer!",
            company_name="Example Co",
            location="Amsterdam",
        )

        result = normalize_and_deduplicate_listings(
            [first, same_identity_later, punctuation_differs]
        )

        self.assertEqual(len(result), 2)
        self.assertEqual(result[0]["published_at"], "2026-01-01T00:00:00Z")
        self.assertEqual(result[0]["title"], "Senior Engineer")

    def test_incomplete_text_fallback_never_merges(self):
        first = listing(source_listing_id=None, original_url=None, location=None)
        second = listing(source_listing_id=None, original_url=None, location=None)

        self.assertEqual(len(normalize_and_deduplicate_listings([first, second])), 2)

    def test_similar_but_distinct_postings_remain_separate(self):
        base = listing(source_listing_id=None, original_url=None)
        different_company = listing(
            source_listing_id=None,
            original_url=None,
            company_name="Other Co",
        )
        different_location = listing(
            source_listing_id=None,
            original_url=None,
            location="Berlin",
        )
        different_title = listing(
            source_listing_id=None,
            original_url=None,
            title="Staff Engineer",
        )
        different_url = listing(
            source_listing_id=None,
            original_url="https://jobs.example/jobs/2",
        )

        self.assertEqual(
            len(normalize_and_deduplicate_listings(
                [base, different_company, different_location, different_title, different_url]
            )),
            5,
        )

    def test_inputs_are_not_mutated(self):
        first = listing(company_name=None)
        second = listing(company_name="Example Co")
        before = [dict(first), dict(second)]

        normalize_and_deduplicate_listings([first, second])

        self.assertEqual([first, second], before)

    def test_requires_nonempty_source(self):
        with self.assertRaisesRegex(ValueError, "source"):
            normalize_and_deduplicate_listings([listing(source="  ")])


if __name__ == "__main__":
    unittest.main()
