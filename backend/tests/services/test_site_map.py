from app.services.site_map import RouteMatch, RouteName, match_route, page_path


def test_match_route_recognizes_pages_and_their_identifier() -> None:
    assert match_route("/classes") == RouteMatch(RouteName.CLASSES, None)
    assert match_route("/classes/4/") == RouteMatch(RouteName.CLASS_DETAIL, 4)
    assert match_route("/classes/4/dashboard?x=1") == RouteMatch(RouteName.CLASS_DASHBOARD, 4)
    assert match_route("/sessions/7/play#top") == RouteMatch(RouteName.SESSION_PLAYER, 7)
    assert match_route("/reviews/2") == RouteMatch(RouteName.REVIEW, 2)


def test_match_route_rejects_unknown_paths() -> None:
    for path in ("/", "/admin", "/classes/x", "/sessions/1/delete", "https://evil.example/classes"):
        assert match_route(path) is None


def test_page_path_builds_the_frontend_paths() -> None:
    assert page_path(RouteName.SESSION_EDITOR, 3) == "/sessions/3/edit"
    assert page_path(RouteName.CLASSES) == "/classes"
