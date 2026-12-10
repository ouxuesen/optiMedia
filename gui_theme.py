"""Gooey UI patches: tab scroll-to-top, uniform blue Start, dropdown alignment."""

from __future__ import annotations

import sys

import wx


def _is_windows() -> bool:
    return sys.platform == "win32"


def _footer_font_pt() -> int:
    # Windows 默认字体偏大 + DPI 缩放，13pt 在固定高度里会裁切
    return 11 if _is_windows() else 13


def _tab_font_pt(kind: str) -> int:
    if kind == "top":
        return 12 if _is_windows() else 15
    return 11 if _is_windows() else 13


def _tab_pad(kind: str) -> tuple[int, int]:
    if kind == "top":
        return (24, 10) if _is_windows() else (36, 14)
    return (16, 8) if _is_windows() else (24, 10)


def _btn_size() -> tuple[int, int]:
    # Windows 需更宽以容纳「取消/开始/编辑」等；高度也略增避免字被切
    return (132, 36) if _is_windows() else (120, 40)


def _chooser_btn_size() -> tuple[int, int]:
    return (96, 30) if _is_windows() else (100, 32)


# 兼容旧常量名（运行时按平台取值）
BTN_SIZE = _btn_size()
CHOOSER_BTN_SIZE = _chooser_btn_size()


def apply_gui_theme() -> None:
    """Monkey-patch Gooey widgets before the GUI window is created."""
    _patch_config_scroll_to_top()
    _patch_footer_buttons()
    _patch_tab_styles()
    _patch_dropdown_alignment()
    _patch_chooser_ux()
    _patch_input_file_dir_xor()
    _patch_checkbox_default_true()
    _patch_label_clipping()


def _style_native_notebook(notebook: wx.Notebook, *, point_size: int, pad: tuple[int, int]) -> None:
    """Native tabs: larger font + padding so tabs look bigger and more spaced."""
    font = notebook.GetFont()
    font.SetPointSize(point_size)
    font.SetWeight(wx.FONTWEIGHT_BOLD)
    notebook.SetFont(font)
    try:
        notebook.SetPadding(wx.Size(pad[0], pad[1]))
    except Exception:
        pass


def _patch_tab_styles() -> None:
    """
    Restore native wx.Notebook for top tabs (image / video),
    and widen spacing between the two tabs via padding + title gaps.
    """
    from gooey.gui.components.tabbar import Tabbar
    from gooey.gui.components.config import TabbedConfigPage

    if getattr(Tabbar, "_optimedia_tab_patched", False):
        return

    def tabbar_layout(self):  # type: ignore[no-untyped-def]
        # Native notebook (created in Tabbar.__init__)
        for group, panel in zip(self.options, self.configPanels):
            panel.Reparent(self.notebook)
            # Leading/trailing spaces increase visual gap between image & video
            self.notebook.AddPage(panel, f"    {group}    ")
            self.notebook.Layout()

        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(self.notebook, 1, wx.EXPAND)
        self.SetSizer(sizer)
        self.Layout()
        _style_native_notebook(
            self.notebook,
            point_size=_tab_font_pt("top"),
            pad=_tab_pad("top"),
        )

    def group_layout(self):  # type: ignore[no-untyped-def]
        # Restore native Notebook for 输入/输出、压缩参数…
        self.notebook = wx.Notebook(self, style=wx.BK_DEFAULT)
        panels = [wx.Panel(self.notebook) for _ in self.rawWidgets["contents"]]
        sizers = [wx.BoxSizer(wx.VERTICAL) for _ in panels]
        for group, panel, sizer in zip(self.rawWidgets["contents"], panels, sizers):
            self.makeGroup(panel, sizer, group, 0, wx.EXPAND)
            panel.SetSizer(sizer)
            panel.Layout()
            name = self.getName(group)
            self.notebook.AddPage(panel, f"  {name}  ")
            self.notebook.Layout()
        _sizer = wx.BoxSizer(wx.VERTICAL)
        _sizer.Add(self.notebook, 1, wx.EXPAND)
        self.SetSizer(_sizer)
        self.Layout()
        _style_native_notebook(
            self.notebook,
            point_size=_tab_font_pt("group"),
            pad=_tab_pad("group"),
        )

    Tabbar.layoutComponent = tabbar_layout  # type: ignore[method-assign]
    TabbedConfigPage.layoutComponent = group_layout  # type: ignore[method-assign]
    Tabbar._optimedia_tab_patched = True  # type: ignore[attr-defined]


def _patch_input_file_dir_xor() -> None:
    """GUI 拦截：输入文件 / 输入文件夹必须二选一（不能都空，也不能都填）。"""
    import os

    from gooey.gui.components.config import ConfigPage

    if getattr(ConfigPage, "_optimedia_xor_patched", False):
        return

    _orig_valid = ConfigPage.isValid
    _orig_display = ConfigPage.displayErrors
    _orig_reset = ConfigPage.resetErrors

    def _has_files(raw) -> bool:  # type: ignore[no-untyped-def]
        if raw is None:
            return False
        text = str(raw).strip()
        if not text or text == "[]":
            return False
        parts = (
            text.replace("\r\n", "\n")
            .replace("\r", "\n")
            .replace(os.pathsep, "\n")
            .split("\n")
        )
        return any(p.strip() and p.strip() != "[]" for p in parts)

    def _find_pair(self):  # type: ignore[no-untyped-def]
        files_w = dir_w = None
        for w in self.reifiedWidgets:
            dest = ""
            try:
                dest = str(w.info.get("data", {}).get("dest") or "")
            except Exception:
                dest = ""
            wid = str(getattr(w, "_id", "") or "")
            if dest == "input" or wid == "input":
                files_w = w
            elif dest == "dir" or wid in {"dir", "--dir"}:
                dir_w = w
        return files_w, dir_w

    def _xor_error(self):  # type: ignore[no-untyped-def]
        files_w, dir_w = _find_pair(self)
        if files_w is None or dir_w is None:
            return None, None, None
        has_files = _has_files(files_w.getWidgetValue())
        has_dir = bool(str(dir_w.getWidgetValue() or "").strip())
        if has_files and has_dir:
            return files_w, dir_w, "输入文件与输入文件夹请二选一，不要同时选择"
        if not has_files and not has_dir:
            return files_w, dir_w, "请选择输入文件或输入文件夹（二选一）"
        return files_w, dir_w, None

    def isValid(self):  # type: ignore[no-untyped-def]
        if not _orig_valid(self):
            return False
        _, _, err = _xor_error(self)
        return err is None

    def displayErrors(self):  # type: ignore[no-untyped-def]
        _orig_display(self)
        files_w, dir_w, err = _xor_error(self)
        if err and files_w and dir_w:
            for w in (files_w, dir_w):
                w.setErrorString(err)
                w.showErrorString(True)
                try:
                    w.Layout()
                except Exception:
                    pass

    def resetErrors(self):  # type: ignore[no-untyped-def]
        _orig_reset(self)
        files_w, dir_w = _find_pair(self)
        for w in (files_w, dir_w):
            if w is None:
                continue
            w.setErrorString("")
            w.showErrorString(False)

    ConfigPage.isValid = isValid  # type: ignore[method-assign]
    ConfigPage.displayErrors = displayErrors  # type: ignore[method-assign]
    ConfigPage.resetErrors = resetErrors  # type: ignore[method-assign]
    ConfigPage._optimedia_xor_patched = True  # type: ignore[attr-defined]


def _patch_config_scroll_to_top() -> None:
    """When switching image/video tabs, scroll content back to the top."""
    from gooey.gui.components.config import ConfigPage

    if getattr(ConfigPage, "_optimedia_scroll_patched", False):
        return

    _orig_init = ConfigPage.__init__

    def _init(self, parent, rawWidgets, buildSpec, *args, **kwargs):  # type: ignore[no-untyped-def]
        _orig_init(self, parent, rawWidgets, buildSpec, *args, **kwargs)
        self.SetupScrolling(scroll_x=False, scrollToTop=True)
        self.Scroll(0, 0)
        self.Bind(wx.EVT_SHOW, self._optimedia_on_show)

    def _on_show(self, event):  # type: ignore[no-untyped-def]
        if event.IsShown():
            self.Scroll(0, 0)
            wx.CallAfter(self.Scroll, 0, 0)
        event.Skip()

    ConfigPage.__init__ = _init  # type: ignore[method-assign]
    ConfigPage._optimedia_on_show = _on_show  # type: ignore[attr-defined]
    ConfigPage._optimedia_scroll_patched = True  # type: ignore[attr-defined]


def _patch_footer_buttons() -> None:
    """
    Bottom bar: all buttons are GenButton with identical size/font.
    Native wx.Button on macOS ignores size when coloured / bold — that made「开始」look bigger.
    """
    from gooey.gui.components.footer import Footer
    from gooey.gui.lang.i18n import _
    from wx.lib.buttons import GenButton

    if getattr(Footer, "_optimedia_btn_patched", False):
        return

    def _same_font(btn: wx.Window) -> None:
        font = btn.GetFont()
        font.SetPointSize(_footer_font_pt())
        font.SetWeight(wx.FONTWEIGHT_NORMAL)
        btn.SetFont(font)

    def _fit_btn_size(btn: wx.Window, label: str) -> tuple[int, int]:
        """按文字实测宽度定尺寸，避免 Windows DPI 下裁切。"""
        base_w, base_h = _btn_size()
        _same_font(btn)
        try:
            tw, th = btn.GetTextExtent(label or "开始")
        except Exception:
            tw, th = (base_w - 24, base_h - 12)
        # 左右各留边；Windows GenButton 绘制边框更吃宽度
        pad_x = 28 if _is_windows() else 24
        pad_y = 14 if _is_windows() else 12
        w = max(base_w, int(tw) + pad_x)
        h = max(base_h, int(th) + pad_y)
        return (w, h)

    def _apply_btn_box(btn: wx.Window, size: tuple[int, int]) -> None:
        btn.SetMinSize(size)
        # Windows 不要强行 MaxSize=固定值，否则长文案（如「重新开始」）被裁
        if not _is_windows():
            btn.SetMaxSize(size)
        btn.SetSize(size)

    def _button(self, label=None, style=None, event_id=-1):  # type: ignore[no-untyped-def]
        start_labels = {_("start"), "Start", "开始", "開始"}
        is_start = label in start_labels
        text = label or ""

        # Windows 用原生按钮文字渲染更稳；macOS 仍用 GenButton 才能可靠上色
        if _is_windows():
            btn = wx.Button(self, id=event_id, label=text)
        else:
            btn = GenButton(self, id=event_id, label=text, size=_btn_size())
            btn.SetBezelWidth(1)
            btn.SetUseFocusIndicator(False)

        size = _fit_btn_size(btn, text)
        _apply_btn_box(btn, size)
        _same_font(btn)
        if is_start:
            btn.SetBackgroundColour(wx.Colour(30, 136, 229))
            btn.SetForegroundColour(wx.Colour(255, 255, 255))
        else:
            btn.SetBackgroundColour(wx.Colour(245, 245, 245))
            btn.SetForegroundColour(wx.Colour(33, 33, 33))
        return btn

    def _init_components(self):  # type: ignore[no-untyped-def]
        self.SetMinSize((30, 72 if not _is_windows() else 64))
        from gooey.gui import events
        from gooey.gui.lang.i18n import _

        self.cancel_button = self.button(_("cancel"), wx.ID_CANCEL, event_id=events.WINDOW_CANCEL)
        self.stop_button = self.button(_("stop"), wx.ID_OK, event_id=events.WINDOW_STOP)
        self.start_button = self.button(_("start"), wx.ID_OK, event_id=int(events.WINDOW_START))
        self.close_button = self.button(_("close"), wx.ID_OK, event_id=int(events.WINDOW_CLOSE))
        self.restart_button = self.button(_("restart"), wx.ID_OK, event_id=int(events.WINDOW_RESTART))
        self.edit_button = self.button(_("edit"), wx.ID_OK, event_id=int(events.WINDOW_EDIT))
        self.progress_bar = wx.Gauge(self, range=100)
        self.time_remaining_text = wx.StaticText(self)
        self.buttons = [
            self.cancel_button,
            self.start_button,
            self.stop_button,
            self.close_button,
            self.restart_button,
            self.edit_button,
        ]
        # 统一为「最宽」按钮尺寸，视觉整齐且都能放下最长文案
        max_w = max(b.GetMinSize()[0] for b in self.buttons)
        max_h = max(b.GetMinSize()[1] for b in self.buttons)
        uniform = (max_w, max_h)
        for b in self.buttons:
            _apply_btn_box(b, uniform)
            _same_font(b)
        self._optimedia_btn_box = uniform  # type: ignore[attr-defined]
        if self.buildSpec["disable_stop_button"]:
            self.stop_button.Enable(False)

    def _do_layout(self):  # type: ignore[no-untyped-def]
        self.SetBackgroundColour(self.buildSpec["footer_bg_color"])
        self.stop_button.Hide()
        self.restart_button.Hide()

        v_sizer = wx.BoxSizer(wx.VERTICAL)
        h_sizer = wx.BoxSizer(wx.HORIZONTAL)

        h_sizer.Add(
            self.progress_bar,
            1,
            wx.ALIGN_LEFT | wx.ALIGN_CENTER_VERTICAL | wx.LEFT,
            20,
        )
        h_sizer.Add(self.time_remaining_text, 0, wx.LEFT | wx.ALIGN_CENTER_VERTICAL, 20)
        h_sizer.AddStretchSpacer(1)
        # Fixed size flags — no proportional growth
        for btn, right in (
            (self.cancel_button, 12),
            (self.start_button, 12),
            (self.stop_button, 12),
            (self.edit_button, 10),
            (self.restart_button, 10),
            (self.close_button, 20),
        ):
            h_sizer.Add(btn, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, right)

        self.edit_button.Hide()
        self.restart_button.Hide()
        self.close_button.Hide()
        self.progress_bar.Hide()

        v_sizer.AddStretchSpacer(1)
        v_sizer.Add(h_sizer, 0, wx.EXPAND | wx.TOP | wx.BOTTOM, 8)
        v_sizer.AddStretchSpacer(1)
        self.SetSizer(v_sizer)

        def _lock_sizes(_evt=None):  # type: ignore[no-untyped-def]
            box = getattr(self, "_optimedia_btn_box", _btn_size())
            for b in self.buttons:
                _apply_btn_box(b, box)
            self.Layout()

        wx.CallAfter(_lock_sizes)

    Footer.button = _button  # type: ignore[method-assign]
    Footer._init_components = _init_components  # type: ignore[method-assign]
    Footer._do_layout = _do_layout  # type: ignore[method-assign]
    Footer._optimedia_btn_patched = True  # type: ignore[attr-defined]


def _patch_dropdown_alignment() -> None:
    """Fix ComboBox vertical text offset: use readonly + consistent sizing."""
    from gooey.gui.components.widgets.dropdown import Dropdown
    from gooey.gui.lang.i18n import _

    if getattr(Dropdown, "_optimedia_dd_patched", False):
        return

    def getWidget(self, parent, *args, **options):  # type: ignore[no-untyped-def]
        default = _("select_option")
        choices = [str(default)] + [str(c) for c in self._meta["choices"]]
        widget = wx.ComboBox(
            parent=parent,
            id=-1,
            value=str(default),
            choices=choices,
            style=wx.CB_READONLY,
        )
        # Avoid odd vertical clipping / offset of selected text
        widget.SetMinSize((-1, 28))
        return widget

    Dropdown.getWidget = getWidget  # type: ignore[method-assign]
    Dropdown._optimedia_dd_patched = True  # type: ignore[attr-defined]


def _patch_chooser_ux() -> None:
    """
    Chooser UX:
    - Browse 右侧增加「清空」
    - 多选文件：空值不显示 []；每项一行；输入框高度 1–5 行自适应
    """
    import os

    from gooey.gui.components.widgets.core.chooser import Chooser, MultiFileChooser
    from gooey.gui.components.widgets.core.text_input import TextInput
    from gooey.gui.util.filedrop import FileDrop

    if getattr(Chooser, "_optimedia_chooser_patched", False):
        return

    LINE_HEIGHT = 22
    MAX_LINES = 5

    def _normalize_paths(value) -> list:  # type: ignore[no-untyped-def]
        if value is None:
            return []
        if isinstance(value, (list, tuple)):
            return [str(p).strip() for p in value if str(p).strip() and str(p).strip() != "[]"]
        text = str(value).strip()
        if not text or text == "[]":
            return []
        # support both pathsep and newlines in the box
        unified = text.replace("\r\n", "\n").replace("\r", "\n").replace(os.pathsep, "\n")
        return [p.strip() for p in unified.split("\n") if p.strip() and p.strip() != "[]"]

    def _bubble_layout(widget: wx.Window) -> None:
        p = widget
        while p is not None:
            try:
                p.Layout()
            except Exception:
                break
            p = p.GetParent()

    def _resize_multifile(chooser, n_paths: int) -> None:  # type: ignore[no-untyped-def]
        n = max(1, min(MAX_LINES, n_paths if n_paths > 0 else 1))
        height = LINE_HEIGHT * n + 10
        try:
            chooser.widget.widget.SetMinSize((-1, height))
            chooser.widget.SetMinSize((-1, height))
            chooser.SetMinSize((-1, height + 4))
        except Exception:
            pass
        _bubble_layout(chooser)

    # TextInput: never render Python list repr like []
    _orig_text_set = TextInput.setValue

    def text_set_value(self, value):  # type: ignore[no-untyped-def]
        if value is None or value == [] or value == () or str(value).strip() in {"", "[]"}:
            self.widget.Clear()
            self.widget.SetInsertionPoint(0)
            return
        _orig_text_set(self, value)

    TextInput.setValue = text_set_value  # type: ignore[method-assign]

    def chooser_init(self, parent, *args, **kwargs):  # type: ignore[no-untyped-def]
        wx.Panel.__init__(self, parent)
        self.options = parent._options
        button_label = kwargs.pop("label", None)
        if button_label is None:
            from gooey.gui.lang.i18n import _

            button_label = _("browse")

        is_multi = isinstance(self, MultiFileChooser)
        tc_kwargs = dict(kwargs)
        if is_multi:
            style = int(tc_kwargs.get("style", 0) or 0)
            tc_kwargs["style"] = style | wx.TE_MULTILINE | wx.TE_RICH2 | wx.HSCROLL

        self.widget = TextInput(self, *args, **tc_kwargs)
        chooser_size = _chooser_btn_size()
        self.button = wx.Button(self, label=button_label)
        if _is_windows():
            font = self.button.GetFont()
            font.SetPointSize(10)
            self.button.SetFont(font)
            tw, th = self.button.GetTextExtent(button_label or "浏览")
            chooser_size = (max(chooser_size[0], int(tw) + 24), max(chooser_size[1], int(th) + 10))
        self.button.SetMinSize(chooser_size)
        self.button.Bind(wx.EVT_BUTTON, self.spawnDialog)

        self.clear_button = wx.Button(self, label="清空")
        if _is_windows():
            font = self.clear_button.GetFont()
            font.SetPointSize(10)
            self.clear_button.SetFont(font)
            tw, th = self.clear_button.GetTextExtent("清空")
            clear_size = (max(chooser_size[0], int(tw) + 24), max(chooser_size[1], int(th) + 10))
        else:
            clear_size = chooser_size
        self.clear_button.SetMinSize(clear_size)
        self.clear_button.Bind(wx.EVT_BUTTON, self._optimedia_on_clear)

        self.dropTarget = FileDrop(self.widget, self.dropHandler)
        self.widget.SetDropTarget(self.dropTarget)
        self.layout()
        if is_multi:
            _resize_multifile(self, 0)

    def chooser_layout(self):  # type: ignore[no-untyped-def]
        row = wx.BoxSizer(wx.HORIZONTAL)
        row.Add(self.widget, 1, wx.EXPAND)
        # 保持 init 时按文案量过的尺寸，勿再压回过小常量
        row.Add(self.button, 0, wx.LEFT | wx.ALIGN_CENTER_VERTICAL, 8)
        row.Add(self.clear_button, 0, wx.LEFT | wx.ALIGN_CENTER_VERTICAL, 6)
        wrap = wx.BoxSizer(wx.VERTICAL)
        wrap.Add(row, 0, wx.EXPAND)
        self.SetSizer(wrap)

    def chooser_clear(self, _event=None):  # type: ignore[no-untyped-def]
        self.setValue("")

    def chooser_drop(self, x, y, filenames):  # type: ignore[no-untyped-def]
        if isinstance(self, MultiFileChooser):
            existing = _normalize_paths(self.widget.getValue())
            merged = existing + [f for f in filenames if f]
            # de-dupe keep order
            seen = set()
            paths = []
            for p in merged:
                if p not in seen:
                    seen.add(p)
                    paths.append(p)
            self.setValue("\n".join(paths))
        else:
            sep = self.options.get("pathsep", os.pathsep)
            self.widget.setValue(sep.join(filenames))
        return True

    def multifile_get_result(self, dialog):  # type: ignore[no-untyped-def]
        return "\n".join(dialog.GetPaths())

    def multifile_set_value(self, value):  # type: ignore[no-untyped-def]
        paths = _normalize_paths(value)
        self.widget.setValue("\n".join(paths))
        _resize_multifile(self, len(paths))

    def multifile_get_value(self):  # type: ignore[no-untyped-def]
        paths = _normalize_paths(self.widget.getValue())
        return os.pathsep.join(paths)

    def chooser_set_value(self, value):  # type: ignore[no-untyped-def]
        if isinstance(self, MultiFileChooser):
            multifile_set_value(self, value)
            return
        if value is None or value == [] or str(value).strip() in {"", "[]"}:
            self.widget.setValue("")
            return
        self.widget.setValue(value)

    Chooser.__init__ = chooser_init  # type: ignore[method-assign]
    Chooser.layout = chooser_layout  # type: ignore[method-assign]
    Chooser._optimedia_on_clear = chooser_clear  # type: ignore[attr-defined]
    Chooser.dropHandler = chooser_drop  # type: ignore[method-assign]
    Chooser.setValue = chooser_set_value  # type: ignore[method-assign]
    MultiFileChooser.getResult = multifile_get_result  # type: ignore[method-assign]
    MultiFileChooser.getValue = multifile_get_value  # type: ignore[method-assign]
    Chooser._optimedia_chooser_patched = True  # type: ignore[attr-defined]


def _patch_checkbox_default_true() -> None:
    """
    When a CheckBox defaults to True, unchecked must emit --no-<flag>
    so argparse store_false counterparts can turn it off.
    """
    from gooey.gui import formatters

    if getattr(formatters, "_optimedia_cb_patched", False):
        return

    def checkbox(metadata, value):  # type: ignore[no-untyped-def]
        commands = metadata.get("commands") or []
        if not commands:
            return None
        cmd = commands[0]
        if value:
            return cmd
        # default True → emit --no-xxx so GUI uncheck works
        if metadata.get("default") is True and isinstance(cmd, str) and cmd.startswith("--"):
            return "--no-" + cmd[2:]
        return None

    formatters.checkbox = checkbox
    formatters._optimedia_cb_patched = True  # type: ignore[attr-defined]


def _patch_label_clipping() -> None:
    """
    Fix macOS clipping the top of bold Chinese labels (处理类型 / 高度 / 目标宽度…).

    Gooey puts help_text with sizer proportion=1, which also squeezes label height
    in 2-column rows. Use fixed proportion and give labels extra vertical room.
    """
    from gooey.gui.components.widgets.bases import TextContainer
    from gooey.gui.util import wx_util

    if getattr(TextContainer, "_optimedia_label_patched", False):
        return

    def arrange(self, *args, **kwargs):  # type: ignore[no-untyped-def]
        wx_util.make_bold(self.label)
        wx_util.withColor(self.label, self._options["label_color"])
        wx_util.withColor(self.help_text, self._options["help_color"])
        wx_util.withColor(self.error, self._options["error_color"])

        self.help_text.SetMinSize((0, -1))

        layout = wx.BoxSizer(wx.VERTICAL)

        if self._options.get("show_label", True):
            # Bold CJK glyphs need more ascent than wx often allocates
            char_h = self.label.GetCharHeight()
            self.label.SetMinSize((-1, max(char_h + 8, 24)))
            layout.Add(self.label, 0, wx.EXPAND | wx.TOP, 4)
        else:
            self.label.Show(False)
            layout.AddStretchSpacer(1)

        layout.AddSpacer(4)
        if self.help_text and self._options.get("show_help", True):
            # proportion 0: don't vertically stretch/squeeze sibling columns
            layout.Add(self.help_text, 0, wx.EXPAND)
            layout.AddSpacer(4)
        else:
            self.help_text.Show(False)
            layout.AddStretchSpacer(1)

        layout.Add(self.getSublayout(), 0, wx.EXPAND)
        layout.Add(self.error, 0, wx.EXPAND)
        self.error.Hide()
        return layout

    TextContainer.arrange = arrange  # type: ignore[method-assign]
    TextContainer._optimedia_label_patched = True  # type: ignore[attr-defined]

    # CheckBox overrides arrange(); apply the same label height fix
    from gooey.gui.components.widgets.checkbox import CheckBox

    if getattr(CheckBox, "_optimedia_label_patched", False):
        return

    def cb_arrange(self, *args, **kwargs):  # type: ignore[no-untyped-def]
        wx_util.make_bold(self.label)
        wx_util.withColor(self.label, self._options["label_color"])
        wx_util.withColor(self.help_text, self._options["help_color"])
        wx_util.withColor(self.error, self._options["error_color"])
        self.error.Hide()
        self.help_text.SetMinSize((0, -1))

        layout = wx.BoxSizer(wx.VERTICAL)
        if self._options.get("show_label", True):
            char_h = self.label.GetCharHeight()
            self.label.SetMinSize((-1, max(char_h + 8, 24)))
            layout.Add(self.label, 0, wx.EXPAND | wx.TOP, 4)
        else:
            self.label.Show(False)
            layout.AddStretchSpacer(1)

        layout.AddSpacer(4)
        if self.help_text:
            hsizer = wx.BoxSizer(wx.HORIZONTAL)
            hsizer.Add(self.widget, 0, wx.ALIGN_CENTER_VERTICAL)
            hsizer.Add(self.help_text, 1, wx.EXPAND | wx.LEFT, 6)
            layout.Add(hsizer, 0, wx.EXPAND)
            layout.AddSpacer(4)
        else:
            layout.Add(self.widget, 0, wx.EXPAND)
            layout.AddStretchSpacer(1)
        return layout

    CheckBox.arrange = cb_arrange  # type: ignore[method-assign]
    CheckBox._optimedia_label_patched = True  # type: ignore[attr-defined]
