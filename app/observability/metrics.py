from prometheus_client import Counter, Gauge, Histogram

HTTP_REQUESTS = Counter(
    "deployguard_http_requests_total", "HTTP requests", ["method", "path", "status"]
)
HTTP_DURATION = Histogram(
    "deployguard_http_request_duration_seconds", "HTTP request latency", ["method", "path"]
)
DEPLOYMENTS = Counter(
    "deployguard_deployments_total", "Deployment lifecycle events", ["environment", "event"]
)
OPEN_INCIDENTS = Gauge("deployguard_open_incidents", "Current unresolved incidents")
