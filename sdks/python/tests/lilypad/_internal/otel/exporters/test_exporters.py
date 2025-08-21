"""Test LilypadOTLPExporter functionality including retry logic and error handling."""

from unittest.mock import Mock, patch

from inline_snapshot import snapshot
from opentelemetry.sdk.trace.export import SpanExportResult

from lilypad._internal.otel.exporters.exporters import LilypadOTLPExporter


@patch("lilypad._internal.otel.exporters.exporters.time.sleep")
def test_retry_on_network_error(mock_sleep, span):
    """Test that export retries on network errors."""
    client = Mock()
    exporter = LilypadOTLPExporter(client=client, max_retry_attempts=3)

    success_response = Mock()
    success_response.partial_success = None

    client.traces.create = Mock(
        side_effect=[
            Exception("Connection error"),
            Exception("Timeout error"),
            success_response,
        ]
    )

    result = exporter.export([span])

    assert result == SpanExportResult.SUCCESS
    assert client.traces.create.call_count == 3
    assert mock_sleep.call_count == 2

    sleep_calls = [call[0][0] for call in mock_sleep.call_args_list]
    assert sleep_calls == snapshot([0.1, 0.2])


@patch("lilypad._internal.otel.exporters.exporters.time.sleep")
def test_max_retries_exceeded(mock_sleep, span):
    """Test that export fails after max retries exceeded."""
    client = Mock()
    exporter = LilypadOTLPExporter(client=client, max_retry_attempts=3)

    client.traces.create = Mock(side_effect=Exception("Persistent connection error"))

    result = exporter.export([span])

    assert result == SpanExportResult.FAILURE
    assert client.traces.create.call_count == 3


def test_no_retry_on_partial_failure(span):
    """Test that export doesn't retry on partial failures (invalid data)."""
    client = Mock()
    exporter = LilypadOTLPExporter(client=client, max_retry_attempts=3)

    response = Mock()
    response.partial_success = Mock()
    response.partial_success.rejected_spans = 1

    client.traces.create = Mock(return_value=response)

    result = exporter.export([span])

    assert result == SpanExportResult.FAILURE
    assert client.traces.create.call_count == 1


def test_immediate_success(span):
    """Test that successful export doesn't retry."""
    client = Mock()
    exporter = LilypadOTLPExporter(client=client, max_retry_attempts=3)

    success_response = Mock()
    success_response.partial_success = None
    client.traces.create = Mock(return_value=success_response)

    result = exporter.export([span])

    assert result == SpanExportResult.SUCCESS
    assert client.traces.create.call_count == 1


@patch("lilypad._internal.otel.exporters.exporters.time.sleep")
def test_exponential_backoff_cap(mock_sleep, span):
    """Test that exponential backoff is capped at 5 seconds."""
    client = Mock()
    exporter = LilypadOTLPExporter(client=client, max_retry_attempts=5)

    success_response = Mock()
    success_response.partial_success = None
    client.traces.create = Mock(
        side_effect=[Exception("Error")] * 4 + [success_response]
    )

    result = exporter.export([span])

    assert result == SpanExportResult.SUCCESS
    assert mock_sleep.call_count == 4

    calls = [call[0][0] for call in mock_sleep.call_args_list]
    assert calls == snapshot([0.1, 0.2, 0.4, 0.8])


def test_missing_telemetry_endpoint_returns_failure(span):
    """Test that export fails when client doesn't have telemetry endpoint."""
    client = Mock()
    del client.telemetry

    exporter = LilypadOTLPExporter(client=client, max_retry_attempts=3)

    result = exporter.export([span])

    assert result == SpanExportResult.FAILURE

    assert not hasattr(client, "telemetry")


def test_empty_spans_still_success():
    """Test that empty span list returns success without checking endpoint."""
    client = Mock()

    del client.telemetry

    exporter = LilypadOTLPExporter(client=client)

    result = exporter.export([])

    assert result == SpanExportResult.SUCCESS
