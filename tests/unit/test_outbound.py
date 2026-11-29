"""webapp/services/outbound.py: webhooks and the issue tracker can't be pointed at the cloud metadata service."""
from __future__ import annotations

import socket

import pytest

from webapp.services import outbound
from webapp.services.issue_tracker import IssueError
from webapp.services.notifier import NotifyError, _post


def resolver(*addresses):
    def resolve(host, port, proto=0):
        return [(socket.AF_INET, socket.SOCK_STREAM, proto, "", (a, port)) for a in addresses]
    return resolve


@pytest.mark.parametrize("url", ["http://169.254.169.254/latest/meta-data/", "http://[fe80::1]/x",
                                 "http://100.100.100.200/latest/meta-data"])
def test_metadata_and_link_local_addresses_are_refused(url):
    with pytest.raises(outbound.OutboundError, match="metadata or link-local"):
        outbound.check(url, environ={})


def test_a_name_that_resolves_to_the_metadata_service_is_refused():
    with pytest.raises(outbound.OutboundError, match="metadata"):
        outbound.check("https://looks-harmless.test/hook", environ={}, resolve=resolver("169.254.169.254"))


def test_ordinary_and_local_addresses_still_work():
    outbound.check("https://hooks.slack.test/T1", environ={}, resolve=resolver("203.0.113.7"))
    outbound.check("http://127.0.0.1:8080/hook", environ={})  # a local relay or the tests' fake trackers
    outbound.check("https://unknown.invalid/hook", environ={}, resolve=lambda *a, **k: (_ for _ in ()).throw(
        socket.gaierror("no such name")))  # the request itself reports it


def test_with_an_allow_list_only_those_hosts_and_their_subdomains():
    env = {"AUTOPLAY_OUTBOUND_HOSTS": "hooks.slack.test, .atlassian.test"}
    outbound.check("https://hooks.slack.test/T1", environ=env, resolve=resolver("203.0.113.7"))
    outbound.check("https://acme.atlassian.test/rest", environ=env, resolve=resolver("203.0.113.8"))
    with pytest.raises(outbound.OutboundError, match="AUTOPLAY_OUTBOUND_HOSTS"):
        outbound.check("https://intranet.corp.test/admin", environ=env, resolve=resolver("10.0.0.5"))


def test_webhooks_and_the_issue_tracker_use_it(monkeypatch):
    calls = []
    monkeypatch.setattr("urllib.request.urlopen", lambda *a, **k: calls.append(a))
    with pytest.raises(NotifyError, match="metadata"):
        _post("http://169.254.169.254/hook", {"text": "x"})
    from webapp.services.issue_tracker import IssueTracker
    tracker = IssueTracker.__new__(IssueTracker)
    with pytest.raises(IssueError, match="not allowed"):
        tracker._post("http://169.254.169.254/rest/api/2/issue", {}, {})
    assert calls == []  # nothing was sent
