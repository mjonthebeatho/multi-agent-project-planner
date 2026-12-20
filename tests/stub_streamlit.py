"""A tiny stand-in for ``streamlit`` so the view code can be executed offline.

It records everything sent to ``st.markdown`` so tests can inspect the HTML, and
lets the workspace page run a whole generation. It is NOT a substitute for
looking at the real app (see README) - it only proves the views run and
produce the expected content for a generated plan.
"""

import types
from unittest.mock import MagicMock


class SessionState(dict):
    def __getattr__(self, key):
        try:
            return self[key]
        except KeyError:
            raise AttributeError(key)

    def __setattr__(self, key, value):
        self[key] = value


class _Ctx(MagicMock):
    pass


class _Col:
    """A column / tab: a context manager whose methods behave like ``st.*``."""

    def __init__(self, st):
        self._st = st

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def __getattr__(self, name):
        return getattr(self._st, name)


def build():
    st = types.ModuleType("streamlit")
    st.session_state = SessionState()
    st.captured = []          # every markdown / html string
    st.messages = []          # (kind, text) for error / warning / info / success / toast
    st.buttons = []           # button labels

    def markdown(body, *a, **k):
        st.captured.append(str(body))

    class _Empty:
        def markdown(self, body, *a, **k):
            st.captured.append(str(body))

        def button(self, label, *a, **k):
            st.buttons.append(label)

        def empty(self):
            pass

    st.markdown = markdown
    st.empty = lambda: _Empty()
    for kind in ("error", "warning", "info", "success", "toast", "caption", "write", "text"):
        setattr(st, kind, (lambda kind: lambda text="", *a, **k: st.messages.append((kind, str(text))))(kind))
    st.button_calls = []                  # (label, kwargs) of every st.button - lets tests fire on_click
    st.input_calls = []                   # (label, kwargs) of every st.text_input

    def button(label, *a, **k):
        st.buttons.append(label)
        st.button_calls.append((label, k))
        return False

    def click(label):
        """Run the on_click callback of the last button with this label (what a real click does)."""
        for lab, k in reversed(st.button_calls):
            if lab == label:
                k["on_click"](*k.get("args", ()))
                return
        raise AssertionError(f"no button {label!r}; have {sorted(set(l for l, _ in st.button_calls))}")

    st.button, st.click = button, click
    st.download_button = lambda label, *a, **k: st.buttons.append(label) or st.__dict__.setdefault("downloads", []).append(k.get("data"))

    def columns(spec, *a, **k):
        n = spec if isinstance(spec, int) else len(spec)
        return [_Col(st) for _ in range(n)]

    st.columns = columns
    st.tabs = lambda labels, *a, **k: [_Col(st) for _ in labels]
    st.query_params = {}
    st.rerun = lambda: None
    st.pills = lambda *a, **k: None
    st.submit_flag = False                # what st.form_submit_button returns
    st.text_values = {}                   # label -> text returned by st.text_area
    st.success = lambda text="", *a, **k: st.messages.append(("success", str(text)))
    st.form = lambda *a, **k: _Ctx()
    st.submit_label = "weekly report"      # only the form whose button label contains this is submitted
    st.form_submit_button = lambda label="", *a, **k: st.submit_flag and st.submit_label in label.lower()
    st.checkbox = lambda *a, **k: False
    st.date_input = lambda label, value=None, **k: value
    st.radio = lambda label, options, index=0, **k: options[index]
    st.text_area = lambda label, value="", **k: st.text_values.get(label, value)
    def text_input(label, value="", **k):
        st.input_calls.append((label, {**k, "value": value}))
        return st.text_values.get(label, value)

    st.text_input = text_input
    st.number_input = lambda *a, **k: 0
    st.selectbox = lambda label, options=(), index=0, **k: list(options)[index] if len(list(options)) else None
    st.container = lambda *a, **k: _Ctx()
    st.expander = lambda label, *a, **k: (st.captured.append(f"[expander] {label}"), _Ctx())[1]
    st.sidebar = _Col(st)
    st.set_page_config = lambda *a, **k: None
    st.divider = lambda *a, **k: None
    st.cache_data = lambda *a, **k: (lambda f: f)
    st.cache_resource = lambda *a, **k: (lambda f: f)
    return st
