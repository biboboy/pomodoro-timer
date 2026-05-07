"""
番茄钟桌面应用（Pomodoro Timer）
使用 customtkinter 构建的现代化桌面番茄工作法计时器

功能：
- 标准 25 分钟工作 / 5 分钟短休息 / 15 分钟长休息
- 环形进度条 + 大字体时间显示
- 开始 / 暂停 / 重置控制
- 自动切换工作与休息模式
- 系统桌面通知
- 自定义时长设置
- 完成番茄数统计
"""

import customtkinter as ctk      # 现代化 GUI 框架（基于 tkinter）
import time                      # 时间处理
import threading                 # 多线程（预留，当前未使用）
from datetime import timedelta   # 时间差计算（预留）
from plyer import notification   # 跨平台桌面通知库
import os                        # 操作系统接口（预留）

# ═══════════════════════════════════════════
#  全局配置
# ═══════════════════════════════════════════

# customtkinter 全局设置
ctk.set_appearance_mode("dark")          # 深色主题
ctk.set_default_color_theme("green")     # 默认配色：绿色

# 字体常量（Segoe UI 是 Windows 现代字体，数字显示清晰）
FONT_DIGIT = ("Segoe UI", 72, "bold")    # 计时器数字：超大粗体
FONT_LABEL = ("Segoe UI", 16)            # 标签文字：常规大小
FONT_BUTTON = ("Segoe UI", 14, "bold")   # 按钮文字：中等粗体
FONT_SMALL = ("Segoe UI", 12)            # 小字：设置项

# 各模式对应的主题色
COLORS = {
    "work": "#2ea043",           # 工作模式 → 绿色
    "short_break": "#1f6feb",    # 短休息 → 蓝色
    "long_break": "#8957e5",     # 长休息 → 紫色
    "bg": "#1a1a2e",             # 窗口背景 → 深蓝黑
}


class PomodoroTimer(ctk.CTk):
    """番茄钟主应用类，继承 customtkinter 的主窗口"""

    def __init__(self):
        """构造函数：初始化状态、配置窗口、构建 UI、刷新显示"""
        super().__init__()

        # ── 运行状态 ──
        self.mode = "work"              # 当前模式：work / short_break / long_break
        self.running = False            # 计时器是否正在运行
        self.paused = False             # 是否处于暂停状态
        self.session_count = 0          # 本轮已完成的番茄（工作周期）数

        # ── 可自定义的时长（单位：分钟） ──
        self.work_duration = 25          # 工作时长，默认 25 分钟
        self.short_break_duration = 5    # 短休息时长，默认 5 分钟
        self.long_break_duration = 15    # 长休息时长，默认 15 分钟
        self.long_break_interval = 4     # 每完成 N 个番茄后进入长休息，默认 4

        self.remaining = self.work_duration * 60  # 当前模式剩余秒数
        self.timer_id = None             # tkinter after() 返回的任务 ID，用于取消定时

        # ── 窗口 ──
        self.title("🍅 番茄钟")          # 窗口标题
        self.geometry("480x620")         # 初始窗口尺寸
        self.minsize(420, 560)           # 最小窗口尺寸（防止 UI 挤压变形）
        self.configure(fg_color=COLORS["bg"])  # 背景色

        # 构建界面 + 首次显示
        self._build_ui()
        self._update_display()

    # ═══════════════════════════════════════════
    #  UI 构建
    # ═══════════════════════════════════════════

    def _build_ui(self):
        """构建所有 GUI 组件"""

        # ── 模式切换区 ──
        mode_frame = ctk.CTkFrame(self, fg_color="transparent")
        mode_frame.pack(pady=(30, 0))  # 上边距 30

        self.mode_var = ctk.StringVar(value="work")  # 绑定 segmented button 的选中值
        self.btn_work = ctk.CTkSegmentedButton(
            mode_frame,
            values=["工作", "短休息", "长休息"],     # 三段式选择按钮
            variable=self.mode_var,                     # 双向绑定
            command=self._on_mode_change,               # 选中回调
            font=FONT_SMALL,
            selected_color=COLORS["work"],              # 当前选中的高亮色
            unselected_color="#2d2d44",                 # 未选中底色
            unselected_hover_color="#3d3d55",           # 未选中悬停色
        )
        self.btn_work.pack()

        # ── 环形进度区 ──
        # canvas 用来绘制圆形进度条
        self.canvas = ctk.CTkCanvas(
            self, width=260, height=260, bg=COLORS["bg"],
            highlightthickness=0
        )
        self.canvas.pack(pady=(25, 10))

        # 计时器数字（使用 place 绝对定位，覆盖在 canvas 上方居中）
        self.label_time = ctk.CTkLabel(
            self, text="25:00", font=FONT_DIGIT,
            text_color="white"
        )
        self.label_time.place(relx=0.5, rely=0.43, anchor="center")

        # 模式状态文字（位于数字下方）
        self.label_status = ctk.CTkLabel(
            self, text="准备工作", font=FONT_LABEL,
            text_color="#a0a0b0"
        )
        self.label_status.place(relx=0.5, rely=0.53, anchor="center")

        # ── 控制按钮区 ──
        btn_frame = ctk.CTkFrame(self, fg_color="transparent")
        btn_frame.pack(pady=(15, 10))

        # 开始/暂停按钮
        self.btn_start = ctk.CTkButton(
            btn_frame, text="开始", font=FONT_BUTTON,
            command=self._toggle_timer,     # 点击切换运行/暂停
            width=120, height=42,
            fg_color=COLORS["work"], hover_color="#238636",
            corner_radius=21,               # 圆角
        )
        self.btn_start.grid(row=0, column=0, padx=8)

        # 重置按钮
        self.btn_reset = ctk.CTkButton(
            btn_frame, text="重置", font=FONT_BUTTON,
            command=self._reset,
            width=90, height=42,
            fg_color="#2d2d44", hover_color="#3d3d55",
            text_color="#c0c0d0",
            corner_radius=21,
        )
        self.btn_reset.grid(row=0, column=1, padx=8)

        # ── 统计 & 设置区 ──
        info_frame = ctk.CTkFrame(self, fg_color="transparent")
        info_frame.pack(pady=(10, 0))

        self.label_count = ctk.CTkLabel(
            info_frame, text="今日完成: 0 个番茄",
            font=FONT_LABEL, text_color="#a0a0b0"
        )
        self.label_count.pack()

        # 折叠设置的触发按钮
        self.setting_visible = False
        self.btn_settings = ctk.CTkButton(
            self, text="设置 ⚙", font=FONT_SMALL,
            command=self._toggle_settings,  # 展开/收起
            width=100, height=30,
            fg_color="transparent", hover_color="#2d2d44",
            text_color="#707080",
        )
        self.btn_settings.pack(pady=(5, 0))

        # 设置面板（初始隐藏）
        self.setting_frame = ctk.CTkFrame(self, fg_color="#15152a")
        self._build_settings()

    def _build_settings(self):
        """构建设置面板的各个输入项"""
        pad = {"padx": 20, "pady": 4}

        # 每行：标签（左） + 输入框（右）
        row = ctk.CTkFrame(self.setting_frame, fg_color="transparent")
        row.pack(pady=(10, 0))
        ctk.CTkLabel(row, text="工作时长 (分)", font=FONT_SMALL,
                     width=130, anchor="w").pack(side="left", **pad)
        self.entry_work = ctk.CTkEntry(row, width=70, font=FONT_SMALL,
                                       justify="center")
        self.entry_work.insert(0, str(self.work_duration))
        self.entry_work.pack(side="left", **pad)

        row2 = ctk.CTkFrame(self.setting_frame, fg_color="transparent")
        row2.pack()
        ctk.CTkLabel(row2, text="短休息 (分)", font=FONT_SMALL,
                     width=130, anchor="w").pack(side="left", **pad)
        self.entry_short = ctk.CTkEntry(row2, width=70, font=FONT_SMALL,
                                        justify="center")
        self.entry_short.insert(0, str(self.short_break_duration))
        self.entry_short.pack(side="left", **pad)

        row3 = ctk.CTkFrame(self.setting_frame, fg_color="transparent")
        row3.pack()
        ctk.CTkLabel(row3, text="长休息 (分)", font=FONT_SMALL,
                     width=130, anchor="w").pack(side="left", **pad)
        self.entry_long = ctk.CTkEntry(row3, width=70, font=FONT_SMALL,
                                       justify="center")
        self.entry_long.insert(0, str(self.long_break_duration))
        self.entry_long.pack(side="left", **pad)

        row4 = ctk.CTkFrame(self.setting_frame, fg_color="transparent")
        row4.pack()
        ctk.CTkLabel(row4, text="长休息间隔", font=FONT_SMALL,
                     width=130, anchor="w").pack(side="left", **pad)
        self.entry_interval = ctk.CTkEntry(row4, width=70, font=FONT_SMALL,
                                           justify="center")
        self.entry_interval.insert(0, str(self.long_break_interval))
        self.entry_interval.pack(side="left", **pad)

        row5 = ctk.CTkFrame(self.setting_frame, fg_color="transparent")
        row5.pack(pady=(6, 10))
        self.btn_save = ctk.CTkButton(
            row5, text="保存", font=FONT_BUTTON,
            command=self._save_settings,
            width=80, height=30,
            fg_color=COLORS["work"], hover_color="#238636",
            corner_radius=15,
        )
        self.btn_save.pack()

    # ═══════════════════════════════════════════
    #  绘图
    # ═══════════════════════════════════════════

    def _draw_arc(self, progress):
        """
        绘制环形进度条
        progress: 0.0 ~ 1.0 的浮点数，表示完成比例
        """
        self.canvas.delete("all")        # 清空画布，重新绘制
        cx, cy, r = 130, 130, 110        # 圆心坐标 (cx,cy) 和半径 r

        # 底圈（灰色背景环）
        self.canvas.create_oval(
            cx - r, cy - r, cx + r, cy + r,
            outline="#2d2d44", width=10
        )

        # 前景进度弧（从 12 点钟方向开始，顺时针绘制）
        if progress > 0:
            color = COLORS.get(self.mode, COLORS["work"])
            extent = 360 * progress          # 弧的角度
            self.canvas.create_arc(
                cx - r, cy - r, cx + r, cy + r,
                start=90, extent=-extent,     # 90度 = 12点钟方向，负值 = 顺时针
                outline=color, width=10,
                style="arc",
            )

    # ═══════════════════════════════════════════
    #  界面更新
    # ═══════════════════════════════════════════

    def _update_display(self):
        """刷新进度条和数字显示"""
        total = self._get_total()                     # 当前模式的总秒数
        progress = 1 - self.remaining / total if total > 0 else 0  # 已完成比例
        self._draw_arc(progress)

        # 格式化剩余时间 mm:ss
        mins, secs = divmod(int(self.remaining), 60)
        self.label_time.configure(text=f"{mins:02d}:{secs:02d}")

    def _get_total(self):
        """获取当前模式的完整总时长（秒）"""
        return {
            "work": self.work_duration,
            "short_break": self.short_break_duration,
            "long_break": self.long_break_duration,
        }.get(self.mode, self.work_duration) * 60

    def _update_status_text(self):
        """更新模式状态提示文字"""
        labels = {
            "work": "工作中 💪",
            "short_break": "短休息 ☕",
            "long_break": "长休息 🧘",
        }
        self.label_status.configure(text=labels.get(self.mode, ""))

    # ═══════════════════════════════════════════
    #  模式切换
    # ═══════════════════════════════════════════

    def _on_mode_change(self, val):
        """用户点击模式切换按钮时触发"""
        if self.running:
            return  # 计时中不允许切换模式
        mapping = {"工作": "work", "短休息": "short_break", "长休息": "long_break"}
        self.mode = mapping.get(val, "work")
        self.remaining = self._get_total()  # 重置为新模式的总时长
        self._update_display()
        self._update_status_text()
        self._update_mode_colors()

    def _update_mode_colors(self):
        """根据当前模式更新按钮主题色"""
        colors = {"work": COLORS["work"], "short_break": COLORS["short_break"],
                  "long_break": COLORS["long_break"]}
        c = colors.get(self.mode, COLORS["work"])
        self.btn_start.configure(fg_color=c, hover_color=self._darken(c))
        self.label_time.configure(text_color="white")

    @staticmethod
    def _darken(hex_color):
        """将 hex 颜色变暗 30 个单位，用于悬停效果"""
        h = hex_color.lstrip("#")
        r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
        return f"#{max(0,r-30):02x}{max(0,g-30):02x}{max(0,b-30):02x}"

    # ═══════════════════════════════════════════
    #  计时器逻辑
    # ═══════════════════════════════════════════

    def _toggle_timer(self):
        """开始/暂停切换"""
        if not self.running:
            # 当前停止 → 开始
            self.running = True
            self.paused = False
            self.btn_start.configure(text="暂停")
            self._tick()                      # 启动每秒 tick
        elif self.paused:
            # 当前暂停 → 继续
            self.paused = False
            self.btn_start.configure(text="暂停")
            self._tick()
        else:
            # 当前运行 → 暂停
            self.paused = True
            self.btn_start.configure(text="继续")

    def _tick(self):
        """每秒执行一次：减少剩余时间并刷新显示"""
        if not self.running or self.paused:
            return
        if self.remaining <= 0:
            self._timer_complete()
            return
        self.remaining -= 1
        self._update_display()
        # 注册下一次 tick（1 秒后）
        self.timer_id = self.after(1000, self._tick)

    def _reset(self):
        """重置：停止计时、清空定时器、恢复初始时间"""
        self.running = False
        self.paused = False
        if self.timer_id:
            self.after_cancel(self.timer_id)  # 取消待执行的 tick
            self.timer_id = None
        self.remaining = self._get_total()
        self._update_display()
        self.btn_start.configure(text="开始")
        self._update_status_text()

    def _timer_complete(self):
        """计时结束时的处理：记录番茄数、发送通知、自动切换模式"""
        self.running = False
        self.btn_start.configure(text="开始")

        if self.mode == "work":
            # 工作计时结束 → 加一个番茄 → 自动进入休息
            self.session_count += 1
            self.label_count.configure(
                text=f"今日完成: {self.session_count} 个番茄"
            )
            self._notify("番茄完成！", "干得漂亮！该休息一下了 🎉")
            # 判断进入短休息还是长休息
            if self.session_count % self.long_break_interval == 0:
                self._set_mode("long_break")
            else:
                self._set_mode("short_break")
        else:
            # 休息计时结束 → 自动进入工作
            self._notify("休息结束", "休息时间到，继续工作吧 💪")
            self._set_mode("work")

        self._update_display()

    def _set_mode(self, mode):
        """切换到指定模式（不通过 UI 按钮触发，用于自动切换）"""
        self.mode = mode
        self.remaining = self._get_total()
        mapping = {"work": "工作", "short_break": "短休息", "long_break": "长休息"}
        self.mode_var.set(mapping.get(mode, "工作"))
        self._update_status_text()
        self._update_mode_colors()

    def _notify(self, title, msg):
        """发送系统桌面通知（无通知权限时静默降级）"""
        try:
            notification.notify(title=title, message=msg, timeout=5)
        except Exception:
            pass  # 部分系统需要额外配置通知权限，失败时不报错

    # ═══════════════════════════════════════════
    #  设置面板
    # ═══════════════════════════════════════════

    def _toggle_settings(self):
        """展开或收起设置面板"""
        if self.setting_visible:
            self.setting_frame.pack_forget()
            self.setting_visible = False
        else:
            self.setting_frame.pack(fill="x", padx=30, pady=(5, 10))
            self.setting_visible = True

    def _save_settings(self):
        """读取输入框的值，验证并保存设置，无效输入时红色提示 1.5 秒"""
        try:
            w = int(self.entry_work.get())
            s = int(self.entry_short.get())
            l = int(self.entry_long.get())
            i = int(self.entry_interval.get())
            if w < 1 or s < 1 or l < 1 or i < 1:
                raise ValueError
            self.work_duration = w
            self.short_break_duration = s
            self.long_break_duration = l
            self.long_break_interval = i
            self._reset()  # 保存后重置计时器以应用新时长
        except ValueError:
            self.btn_save.configure(text="无效输入!", fg_color="#da3633")
            self.after(1500, lambda: self.btn_save.configure(
                text="保存", fg_color=COLORS["work"]
            ))


# ═══════════════════════════════════════════
#  入口
# ═══════════════════════════════════════════
if __name__ == "__main__":
    app = PomodoroTimer()
    app.mainloop()  # 进入 tkinter 事件循环
