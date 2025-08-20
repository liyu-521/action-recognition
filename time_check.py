import sys
import json
import os
import cv2
from datetime import datetime
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, 
                             QLabel, QLineEdit, QPushButton, QTextEdit, QListWidget,
                             QMessageBox, QTabWidget, QGroupBox, QComboBox, QSlider,
                             QDialog, QDialogButtonBox, QFormLayout, QFileDialog)
from PyQt5.QtCore import Qt, QTimer, pyqtSignal, QMimeData, QLineF
from PyQt5.QtGui import QImage, QPixmap, QDragEnterEvent, QDropEvent, QColor, QPainter, QPen

class VideoPlayer(QWidget):
    timeUpdated = pyqtSignal(float)
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.video_path = ""
        self.cap = None
        self.fps = 0
        self.total_frames = 0
        self.current_frame = 0
        self.paused = True
        self.annotations = []  # 存储动作标注信息
        self.colors = [QColor(255, 0, 0), QColor(0, 255, 0), QColor(0, 0, 255), 
                      QColor(255, 255, 0), QColor(255, 0, 255), QColor(0, 255, 255),
                      QColor(128, 0, 0), QColor(0, 128, 0), QColor(0, 0, 128),
                      QColor(128, 128, 0), QColor(128, 0, 128), QColor(0, 128, 128)]
        
        self.init_ui()
        
    def init_ui(self):
        layout = QVBoxLayout(self)
        
        # 视频显示区域
        self.video_label = QLabel()
        self.video_label.setAlignment(Qt.AlignCenter)
        self.video_label.setMinimumSize(640, 480)
        layout.addWidget(self.video_label)
        
        # 进度条和时间显示
        progress_layout = QHBoxLayout()
        
        # 进度条
        self.progress_slider = QSlider(Qt.Horizontal)
        self.progress_slider.sliderPressed.connect(self.pause)
        self.progress_slider.sliderReleased.connect(self.slider_released)
        progress_layout.addWidget(self.progress_slider)
        
        # 时间显示
        self.time_label = QLabel("00:00/00:00")
        self.time_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.time_label.setMinimumWidth(100)
        progress_layout.addWidget(self.time_label)
        
        layout.addLayout(progress_layout)
        
        # 控制按钮
        control_layout = QHBoxLayout()
        self.play_btn = QPushButton("播放")
        self.play_btn.clicked.connect(self.toggle_play)
        control_layout.addWidget(self.play_btn)
        
        self.mark_btn = QPushButton("标记当前时间")
        self.mark_btn.clicked.connect(self.mark_current_time)
        control_layout.addWidget(self.mark_btn)
        
        layout.addLayout(control_layout)
        
        # 计时器
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update_frame)
        
    def clear_annotations(self):
        """清空所有动作标注"""
        self.annotations = []
        self.update()  # 触发重绘
        
    def load_video(self, video_path):
        # 清空之前的标注
        self.clear_annotations()
        
        self.video_path = video_path
        self.cap = cv2.VideoCapture(video_path)
        if not self.cap.isOpened():
            return False
        
        self.fps = self.cap.get(cv2.CAP_PROP_FPS)
        self.total_frames = int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT))
        self.progress_slider.setRange(0, self.total_frames)
        
        # 计算总时间并更新显示
        total_seconds = self.total_frames / self.fps
        minutes = int(total_seconds // 60)
        seconds = int(total_seconds % 60)
        self.total_time_str = f"{minutes:02d}:{seconds:02d}"
        self.time_label.setText(f"00:00/{self.total_time_str}")
        
        # 显示第一帧
        ret, frame = self.cap.read()
        if ret:
            frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            h, w, ch = frame.shape
            bytes_per_line = ch * w
            q_img = QImage(frame.data, w, h, bytes_per_line, QImage.Format_RGB888)
            self.video_label.setPixmap(QPixmap.fromImage(q_img).scaled(
                self.video_label.width(), self.video_label.height(), Qt.KeepAspectRatio))
        
        return True
        
    def update_frame(self):
        ret, frame = self.cap.read()
        if ret:
            self.current_frame = int(self.cap.get(cv2.CAP_PROP_POS_FRAMES))
            self.progress_slider.setValue(self.current_frame)
            
            # 计算当前时间（秒）
            current_time = self.current_frame / self.fps
            self.timeUpdated.emit(current_time)
            
            # 更新当前时间显示
            minutes = int(current_time // 60)
            seconds = int(current_time % 60)
            self.time_label.setText(f"{minutes:02d}:{seconds:02d}/{self.total_time_str}")
            
            # 显示帧
            frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            h, w, ch = frame.shape
            bytes_per_line = ch * w
            q_img = QImage(frame.data, w, h, bytes_per_line, QImage.Format_RGB888)
            self.video_label.setPixmap(QPixmap.fromImage(q_img).scaled(
                self.video_label.width(), self.video_label.height(), Qt.KeepAspectRatio))
        else:
            # 视频结束，重置到开头
            self.timer.stop()
            self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
            self.current_frame = 0
            self.progress_slider.setValue(0)
            self.time_label.setText(f"00:00/{self.total_time_str}")
            self.play_btn.setText("播放")
            self.paused = True
            
    def toggle_play(self):
        if self.paused:
            interval = int(1000 / self.fps)
            self.timer.start(interval)
            self.play_btn.setText("暂停")
            self.paused = False
        else:
            self.timer.stop()
            self.play_btn.setText("播放")
            self.paused = True
            
    def pause(self):
        self.timer.stop()
        self.play_btn.setText("播放")
        self.paused = True
        
    def slider_released(self):
        frame_pos = self.progress_slider.value()
        self.cap.set(cv2.CAP_PROP_POS_FRAMES, frame_pos)
        self.current_frame = frame_pos
        
        # 更新当前时间显示
        current_time = self.current_frame / self.fps
        minutes = int(current_time // 60)
        seconds = int(current_time % 60)
        self.time_label.setText(f"{minutes:02d}:{seconds:02d}/{self.total_time_str}")
        
        # 显示当前帧
        ret, frame = self.cap.read()
        if ret:
            frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            h, w, ch = frame.shape
            bytes_per_line = ch * w
            q_img = QImage(frame.data, w, h, bytes_per_line, QImage.Format_RGB888)
            self.video_label.setPixmap(QPixmap.fromImage(q_img).scaled(
                self.video_label.width(), self.video_label.height(), Qt.KeepAspectRatio))
        
        if not self.paused:
            interval = int(1000 / self.fps)
            self.timer.start(interval)
            
    def mark_current_time(self):
        if self.cap:
            current_time = self.current_frame / self.fps
            self.timeUpdated.emit(current_time)
            
    def add_annotation(self, action_name, action_id, start_frame, end_frame):
        """添加动作标注到时间轴"""
        color = self.colors[action_id % len(self.colors)]
        self.annotations.append({
            'name': action_name,
            'id': action_id,
            'start': start_frame,
            'end': end_frame,
            'color': color
        })
        self.update()
        
    def paintEvent(self, event):
        """绘制时间轴上的标注"""
        super().paintEvent(event)
        
        if not self.annotations or self.total_frames == 0:
            return
            
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        
        slider_rect = self.progress_slider.geometry()
        y_pos = slider_rect.bottom() + 5
        
        for annotation in self.annotations:
            start_pos = slider_rect.left() + (annotation['start'] / self.total_frames) * slider_rect.width()
            end_pos = slider_rect.left() + (annotation['end'] / self.total_frames) * slider_rect.width()
            
            # 使用QLineF来绘制浮点数坐标的线
            line = QLineF(start_pos, y_pos, end_pos, y_pos)
            pen = QPen(annotation['color'], 2)
            painter.setPen(pen)
            painter.drawLine(line)
            
            # 绘制开始和结束标记
            painter.setBrush(annotation['color'])
            painter.drawEllipse(int(start_pos - 3), int(y_pos - 3), 6, 6)
            painter.drawEllipse(int(end_pos - 3), int(y_pos - 3), 6, 6)
            
    def closeEvent(self, event):
        if self.cap:
            self.cap.release()
        event.accept()

class ConfirmDialog(QDialog):
    def __init__(self, time_str, parent=None):
        super().__init__(parent)
        self.setWindowTitle("确认时间")
        
        layout = QVBoxLayout()
        self.label = QLabel(f"确认使用以下时间:\n{time_str}")
        layout.addWidget(self.label)
        
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        
        self.setLayout(layout)

class VideoAnnotationToolGUI(QMainWindow):
    def __init__(self):
        super().__init__()
        self.annotations_time = {
            'fps': 25,
            'gts': []
        }
        self.annotations_frames = {
            'fps': 25,
            'gts': []
        }
        self.current_video_time = None
        self.current_video_frames = None
        self.video_player = VideoPlayer()
        self.current_time = 0
        
        # 动作名称与编号的映射表
        self.action_mapping = {
            "侧旋转": 0,
            "逆旋转": 1,
            "不旋转": 2,
            "勾手发球": 3,
            "下蹲发球": 4,
            "正手拉": 5,
            "反手拉": 6,
            "侧身拉": 7,
            "正手挑打": 8,
            "反手挑打": 9,
            "反手拧拉": 10,
            "反手撕": 11,
            "正手快带": 12,
            "反手直拍横拉": 13,
            "正手摆短": 14,
            "反手摆短": 15,
            "正手劈长": 16,
            "反手劈长": 17,
            "正手防": 18,
            "反手防": 19,
            "放高球": 20
        }
        
        self.init_ui()
        
    def init_ui(self):
        self.setWindowTitle('视频标注工具 (25fps)')
        self.setGeometry(100, 100, 1000, 800)
        
        # 主窗口布局
        main_widget = QWidget()
        self.setCentralWidget(main_widget)
        main_layout = QVBoxLayout(main_widget)
        
        # 标签页
        self.tab_widget = QTabWidget()
        main_layout.addWidget(self.tab_widget)
        
        # 第一步：上传视频
        upload_tab = QWidget()
        self.setup_upload_tab(upload_tab)
        self.tab_widget.addTab(upload_tab, "上传视频")
        
        # 第二步：标注动作
        annotate_tab = QWidget()
        self.setup_annotate_tab(annotate_tab)
        self.tab_widget.addTab(annotate_tab, "标注动作")
        
        # 第三步：保存结果
        save_tab = QWidget()
        self.setup_save_tab(save_tab)
        self.tab_widget.addTab(save_tab, "保存结果")
        
        # 状态栏
        self.statusBar().showMessage('准备就绪')
        
    def setup_upload_tab(self, tab):
        layout = QVBoxLayout(tab)
        
        # 视频信息输入
        video_group = QGroupBox("上传视频")
        video_layout = QVBoxLayout()
        
        # 拖拽区域
        self.drop_label = QLabel("拖拽视频文件到此处或点击下方按钮选择文件")
        self.drop_label.setAlignment(Qt.AlignCenter)
        self.drop_label.setStyleSheet("""
            QLabel {
                border: 2px dashed #aaa;
                padding: 20px;
                font-size: 16px;
            }
            QLabel:hover {
                border: 2px dashed #555;
            }
        """)
        self.drop_label.setMinimumHeight(100)
        video_layout.addWidget(self.drop_label)
        
        # 启用拖拽功能
        self.drop_label.setAcceptDrops(True)
        self.drop_label.dragEnterEvent = self.dragEnterEvent
        self.drop_label.dropEvent = self.dropEvent
        
        # 浏览按钮
        self.browse_btn = QPushButton("选择视频文件")
        self.browse_btn.clicked.connect(self.browse_video)
        video_layout.addWidget(self.browse_btn)
        
        # 视频信息显示
        self.video_info_label = QLabel("未选择视频")
        video_layout.addWidget(self.video_info_label)
        
        # 上传按钮
        self.upload_btn = QPushButton("加载视频")
        self.upload_btn.clicked.connect(self.load_video)
        self.upload_btn.setEnabled(False)
        video_layout.addWidget(self.upload_btn)
        
        video_group.setLayout(video_layout)
        layout.addWidget(video_group)
        
        # 信息显示区域
        self.info_display = QTextEdit()
        self.info_display.setReadOnly(True)
        layout.addWidget(QLabel("操作信息:"))
        layout.addWidget(self.info_display)
        
    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
            
    def dropEvent(self, event: QDropEvent):
        for url in event.mimeData().urls():
            file_path = url.toLocalFile()
            if file_path.lower().endswith(('.mp4', '.avi', '.mov', '.mkv')):
                self.handle_dropped_video(file_path)
                break
                
    def handle_dropped_video(self, file_path):
        self.video_path = file_path
        self.video_info_label.setText(f"已选择: {os.path.basename(file_path)}")
        self.upload_btn.setEnabled(True)
        self.show_message(f"已拖入视频文件: {os.path.basename(file_path)}")
        
    def browse_video(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self, "选择视频文件", "", "视频文件 (*.mp4 *.avi *.mov *.mkv)"
        )
        if file_path:
            self.video_path = file_path
            self.video_info_label.setText(f"已选择: {os.path.basename(file_path)}")
            self.upload_btn.setEnabled(True)
            self.show_message(f"已选择视频文件: {os.path.basename(file_path)}")
            
    def load_video(self):
        if not hasattr(self, 'video_path') or not self.video_path:
            self.show_message("请先选择视频文件", "error")
            return
            
        # 检查视频帧率
        cap = cv2.VideoCapture(self.video_path)
        fps = cap.get(cv2.CAP_PROP_FPS)
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        cap.release()
        
        if abs(fps - 25) > 0.1:  # 允许微小误差
            self.show_message(f"错误：视频帧率{fps:.2f}≠25，请使用25fps视频", "error")
            return
            
        # 计算视频总长度(秒:帧)
        total_seconds = total_frames / fps
        minutes = int(total_seconds // 60)
        seconds = int(total_seconds % 60)
        frames = int((total_seconds - int(total_seconds)) * fps)
        
        # 计算总帧数(11秒23帧 = 11 * 25 + 23)
        total_frames_calculated = int(seconds * fps + frames)
        
        # 加载视频到播放器
        if not self.video_player.load_video(self.video_path):
            self.show_message("无法打开视频文件", "error")
            return
            
        # 初始化数据结构
        self.current_video_time = {
            'url': os.path.basename(self.video_path),
            'total_frames': total_frames_calculated,
            'actions': []
        }
        self.current_video_frames = {
            'url': os.path.basename(self.video_path),
            'total_frames': total_frames_calculated,
            'actions': []
        }
        
        self.annotations_time['gts'].append(self.current_video_time)
        self.annotations_frames['gts'].append(self.current_video_frames)
        
        # 显示信息
        self.show_message(
            f"√ 已加载视频: {os.path.basename(self.video_path)}\n"
            f"总时长: {minutes}:{seconds:02d}:{frames:02d} (分:秒:帧)\n"
            f"总帧数: {total_frames_calculated} (计算方式: {seconds}秒*25帧+{frames}帧)"
        )
        
        # 切换到标注标签页
        self.tab_widget.setCurrentIndex(1)
        
    def setup_annotate_tab(self, tab):
        layout = QVBoxLayout(tab)
        
        # 视频播放器区域
        self.video_player.timeUpdated.connect(self.update_current_time)
        layout.addWidget(self.video_player)
        
        # 动作标注区域
        annotate_group = QGroupBox("动作标注")
        annotate_layout = QVBoxLayout()
        
        # 动作名称（下拉选择框）
        self.action_combo = QComboBox()
        self.action_combo.addItems(self.action_mapping.keys())
        annotate_layout.addWidget(QLabel("动作名称:"))
        annotate_layout.addWidget(self.action_combo)
        
        # 时间输入区域
        time_layout = QHBoxLayout()
        
        # 开始时间
        self.start_time_edit = QLineEdit()
        self.start_time_edit.setPlaceholderText("开始时间（秒:帧）")
        self.start_time_edit.setReadOnly(True)
        time_layout.addWidget(QLabel("开始时间:"))
        time_layout.addWidget(self.start_time_edit)
        
        # 设置开始时间按钮
        self.set_start_btn = QPushButton("设为开始")
        self.set_start_btn.clicked.connect(self.set_start_time)
        time_layout.addWidget(self.set_start_btn)
        
        annotate_layout.addLayout(time_layout)
        
        # 结束时间
        end_layout = QHBoxLayout()
        
        self.end_time_edit = QLineEdit()
        self.end_time_edit.setPlaceholderText("结束时间（秒:帧）")
        self.end_time_edit.setReadOnly(True)
        end_layout.addWidget(QLabel("结束时间:"))
        end_layout.addWidget(self.end_time_edit)
        
        # 设置结束时间按钮
        self.set_end_btn = QPushButton("设为结束")
        self.set_end_btn.clicked.connect(self.set_end_time)
        end_layout.addWidget(self.set_end_btn)
        
        annotate_layout.addLayout(end_layout)
        
        # 添加动作按钮
        self.add_action_btn = QPushButton("添加动作标注")
        self.add_action_btn.clicked.connect(self.add_action)
        annotate_layout.addWidget(self.add_action_btn)
        
        annotate_group.setLayout(annotate_layout)
        layout.addWidget(annotate_group)
        
        # 已标注动作列表
        self.action_list = QListWidget()
        layout.addWidget(QLabel("已标注动作:"))
        layout.addWidget(self.action_list)
        
    def setup_save_tab(self, tab):
        layout = QVBoxLayout(tab)
        
        # 保存按钮
        self.save_btn = QPushButton("保存标注结果")
        self.save_btn.clicked.connect(self.save_annotations)
        layout.addWidget(self.save_btn)
        
        # 预览区域
        self.preview_time = QTextEdit()
        self.preview_time.setReadOnly(True)
        layout.addWidget(QLabel("时间版本预览:"))
        layout.addWidget(self.preview_time)
        
        self.preview_frames = QTextEdit()
        self.preview_frames.setReadOnly(True)
        layout.addWidget(QLabel("帧数版本预览:"))
        layout.addWidget(self.preview_frames)
        
    def update_current_time(self, current_time):
        """更新当前时间显示"""
        self.current_time = current_time
        seconds = int(current_time)
        frames = int((current_time - seconds) * 25)
        self.statusBar().showMessage(f"当前时间: {seconds}:{frames:02d}")
        
    def set_start_time(self):
        """设置开始时间"""
        seconds = int(self.current_time)
        frames = int((self.current_time - seconds) * 25)
        time_str = f"{seconds}:{frames:02d}"
        
        # 确认对话框
        dialog = ConfirmDialog(f"开始时间: {time_str}", self)
        if dialog.exec_() == QDialog.Accepted:
            self.start_time_edit.setText(time_str)
            self.show_message(f"已设置开始时间: {time_str}")
            
    def set_end_time(self):
        """设置结束时间"""
        seconds = int(self.current_time)
        frames = int((self.current_time - seconds) * 25)
        time_str = f"{seconds}:{frames:02d}"
        
        # 确认对话框
        dialog = ConfirmDialog(f"结束时间: {time_str}", self)
        if dialog.exec_() == QDialog.Accepted:
            self.end_time_edit.setText(time_str)
            self.show_message(f"已设置结束时间: {time_str}")
            
    def validate_time_input(self, time_str):
        """验证SS:FF格式时间并返回秒和帧数"""
        try:
            seconds_str, frames_str = time_str.split(':')
            seconds = int(seconds_str)
            frames = int(frames_str)
            
            if frames >= 25:
                self.show_message(f"× 错误：帧数{frames}≥25，此标注不会被记录", "error")
                return seconds, frames, False  # 返回解析值和有效性
            return seconds, frames, True
        except:
            self.show_message("时间格式应为 秒:帧数（如 01:26 表示1秒26帧）", "error")
            raise ValueError("时间格式应为 秒:帧数（如 01:26 表示1秒26帧）")
    
    def get_action_id(self, action_name):
        """根据动作名称获取对应的编号"""
        return self.action_mapping.get(action_name, -1)
    
    def show_message(self, message, msg_type="info"):
        """显示消息到信息区域"""
        if msg_type == "error":
            self.info_display.append(f'<span style="color:red;">{message}</span>')
        else:
            self.info_display.append(message)
        
        # 滚动到底部
        self.info_display.verticalScrollBar().setValue(
            self.info_display.verticalScrollBar().maximum()
        )
    
    def add_action(self):
        """添加动作标注"""
        if not self.current_video_time:
            self.show_message("请先上传视频", "error")
            return
        
        action_name = self.action_combo.currentText()
        action_id = self.get_action_id(action_name)
        start_input = self.start_time_edit.text().strip()
        end_input = self.end_time_edit.text().strip()
        
        if not action_name or not start_input or not end_input:
            self.show_message("请设置开始和结束时间", "error")
            return
        
        try:
            # 获取开始时间
            start_seconds, start_frames, start_valid = self.validate_time_input(start_input)
            if not start_valid:
                return  # 跳过无效输入
            
            # 获取结束时间
            end_seconds, end_frames, end_valid = self.validate_time_input(end_input)
            if not end_valid:
                return  # 跳过无效输入
            
            # 计算时间版本（秒.帧）
            start_time = start_seconds + start_frames/25
            end_time = end_seconds + end_frames/25
            
            # 计算帧数版本
            start_frame = int(start_seconds * 25 + start_frames)
            end_frame = int(end_seconds * 25 + end_frames)
            
            # 构建两个版本的action（自动添加label_ids字段）
            action_time = {
                "label_names": [action_name],
                "label_ids": [action_id],  # 自动填充编号
                "start_id": round(start_time, 2),  # 保留2位小数
                "end_id": round(end_time, 2)       # 保留2位小数
            }
            
            action_frames = {
                "label_names": [action_name],
                "label_ids": [action_id],  # 自动填充编号
                "start_id": start_frame,    # 转换为总帧数
                "end_id": end_frame         # 转换为总帧数
            }
            
            # 添加到两个版本
            self.current_video_time['actions'].append(action_time)
            self.current_video_frames['actions'].append(action_frames)
            
            # 显示到列表
            self.action_list.addItem(
                f"{action_name} (ID:{action_id}) | 时间: {start_time:.2f}s-{end_time:.2f}s | 总帧数: {start_frame}-{end_frame}"
            )
            
            # 添加到时间轴
            self.video_player.add_annotation(action_name, action_id, start_frame, end_frame)
            
            # 清空输入框
            self.start_time_edit.clear()
            self.end_time_edit.clear()
            
            self.show_message(
                f"√ 已标注: {action_name} (ID:{action_id}) | 时间: {start_time:.2f}s-{end_time:.2f}s | 总帧数: {start_frame}-{end_frame}"
            )
            
        except Exception as e:
            self.show_message(f"添加动作时出错: {str(e)}", "error")
    
    def save_annotations(self):
        """保存两个版本的标注文件"""
        if not self.current_video_time or not self.current_video_time['actions']:
            self.show_message("没有有效的标注数据，不保存文件", "error")
            return

        # 选择保存目录
        save_dir = QFileDialog.getExistingDirectory(self, "选择保存目录")
        if not save_dir:
            return
            
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        base_name = os.path.splitext(self.current_video_time['url'])[0]
        
        try:
            # 第一个文件（时间版本，秒.帧）
            time_filename = os.path.join(save_dir, f"{base_name}_time_{timestamp}.json")
            with open(time_filename, 'w', encoding='utf-8') as f:
                json.dump(self.annotations_time, f, indent=4, ensure_ascii=False)
            
            # 第二个文件（帧数版本）
            frames_filename = os.path.join(save_dir, f"{base_name}_frames_{timestamp}.json")
            with open(frames_filename, 'w', encoding='utf-8') as f:
                json.dump(self.annotations_frames, f, indent=4, ensure_ascii=False)
            
            # 显示保存信息
            self.show_message("\n=== 标注结果已保存 ===")
            self.show_message(f"1. 时间版本: {time_filename}")
            self.show_message(f"2. 帧数版本: {frames_filename}")
            
            # 更新预览
            self.preview_time.setPlainText(
                json.dumps(self.annotations_time, indent=4, ensure_ascii=False)
            )
            self.preview_frames.setPlainText(
                json.dumps(self.annotations_frames, indent=4, ensure_ascii=False)
            )
            
            # 清空当前标注
            self.current_video_time = None
            self.current_video_frames = None
            self.action_list.clear()
            self.video_player.pause()
            self.video_player.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
            self.tab_widget.setCurrentIndex(0)
            
        except Exception as e:
            self.show_message(f"保存文件时出错: {str(e)}", "error")

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = VideoAnnotationToolGUI()
    window.show()
    sys.exit(app.exec_())