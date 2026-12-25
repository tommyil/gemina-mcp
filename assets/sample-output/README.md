# Sample Gemina FileTag responses

Example Gemina FileTag JSON responses (abridged, in the shape the server returns) for the documents in [`../sample-input/`](../sample-input). Use these to:

- Preview the response shape without using your monthly tag allowance.
- Test example code against known good fixtures.
- Document the variation across document types.

The included `invoice.example.json` shows the response for a vendor invoice: the file's descriptive properties and the six filename patterns. A tag holds no supplier and no amounts; over MCP the reply also carries a `search` object (see the [README](../../README.md#the-search-object)). Add more as new sample inputs are contributed.
