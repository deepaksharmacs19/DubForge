# Network retry policy

Google speech recognition, translation and synthesis
use bounded retries for recognized transient failures.

- Maximum three attempts per operation.
- Exponential backoff of one and two seconds.
- Retryable HTTP status codes: 408, 429, 500, 502,
  503 and 504.
- Retry recognized connection failures and timeouts.
- Do not retry permanent HTTP or validation errors.
- Preserve original exception chaining.
- Publish synthesized audio only after successful completion.

Tests use simulated failures and mocked delays without
sending external network requests.

## Limitations

Unknown provider errors are not retried automatically.
The policy does not currently honor Retry-After headers.
Retries can increase total processing time.
