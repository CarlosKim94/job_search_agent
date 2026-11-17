# Arbeitnow source client

The first source client uses Arbeitnow's public Job Board API. The product owner approved it for personal local use, Netherlands and Germany, and a €0 budget (GitHub issue #10, owner comment 6955900574).

The API is public and does not require an API key. The request uses its `page` pagination parameter; the client reads the response's `data` list and `links.next` indicator. It makes at most five sequential page requests with a 10-second timeout. The provider publishes no numeric request limit in the linked documentation; HTTP 429 is surfaced distinctly as `source_rate_limited`, and other source failures use bounded reason codes. No user keywords, location, profile fields, or credentials are sent to Arbeitnow.

Search keywords and the optional region are matched locally against the returned title, company, location, description, and tags. Results are retained only when the source's location text explicitly includes `Netherlands` or `Germany`; if the source omits country names, the listing is conservatively skipped. Coverage may therefore be incomplete. Descriptions are HTML-decoded, stripped, bounded to 20,000 characters, and kept transient for analysis. The result preserves the Arbeitnow listing URL and identifies the source as `Arbeitnow`, satisfying the provider's link-back requirement.

The provider describes the API as available on an as-is basis and may revoke API use. It asks for a link back to Arbeitnow. The client does not host or deploy any service and needs no source credentials. See the provider's [API documentation](https://www.arbeitnow.com/blog/job-board-api) and [API terms](https://www.arbeitnow.com/terms/).
