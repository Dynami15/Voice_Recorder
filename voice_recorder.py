# Copyright (c) 2023 Shaurya and Bhumika
# This file is part of the Shaurya and Bhumika project.


import sys
import queue
import numpy as np
import sounddevice as sd
import soundfile as sf
from PyQt6 import QtCore, QtGui, QtWidgets

# Audio config
SAMPLE_RATE = 44100
CHANNELS = 1
OUTPUT_FILE = "recording.wav"

# Queue for live waveform updates
q = queue.Queue()


class WaveformWidget(QtWidgets.QWidget):
    """Custom widget to draw live waveform"""
    def __init__(self):
        super().__init__()
        self.data = np.zeros(2048)  # bigger buffer for smoother waveform

    def update_waveform(self, chunk):
        samples = chunk[:, 0]  # mono
        if len(samples) >= len(self.data):
            # If chunk is bigger than display buffer, just take the last part
            self.data = samples[-len(self.data):]
        else:
            # Roll left and append new chunk
            self.data = np.roll(self.data, -len(samples))
            self.data[-len(samples):] = samples
        self.update()

    def paintEvent(self, event):
        painter = QtGui.QPainter(self)
        painter.fillRect(self.rect(), QtGui.QColor(15, 15, 15))  # background
        pen = QtGui.QPen(QtGui.QColor(0, 200, 255))
        pen.setWidth(2)
        painter.setPen(pen)

        mid_y = self.height() // 2
        step = self.width() / len(self.data)
        for i in range(len(self.data) - 1):
            x1 = int(i * step)
            y1 = int(mid_y - self.data[i] * mid_y)
            x2 = int((i + 1) * step)
            y2 = int(mid_y - self.data[i + 1] * mid_y)
            painter.drawLine(x1, y1, x2, y2)


class RecorderApp(QtWidgets.QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Recorder")
        self.setGeometry(200, 200, 500, 400)
        self.setStyleSheet("background-color: rgb(25, 25, 25); color: white;")

        # Audio state
        self.is_recording = False
        self.frames = []

        # Central layout
        central_widget = QtWidgets.QWidget()
        self.setCentralWidget(central_widget)
        vbox = QtWidgets.QVBoxLayout(central_widget)

        # Waveform display
        self.waveform = WaveformWidget()
        self.waveform.setMinimumHeight(150)
        vbox.addWidget(self.waveform)

        # Buttons
        btn_layout = QtWidgets.QHBoxLayout()

        self.btn_record = QtWidgets.QPushButton("⏺ Record")
        self.btn_record.setStyleSheet(self._button_style("#ff1744"))
        self.btn_record.clicked.connect(self.toggle_recording)
        btn_layout.addWidget(self.btn_record)

        self.btn_stop = QtWidgets.QPushButton("⏹ Stop")
        self.btn_stop.setStyleSheet(self._button_style("#ff9100"))
        self.btn_stop.clicked.connect(self.stop_recording)
        btn_layout.addWidget(self.btn_stop)

        self.btn_play = QtWidgets.QPushButton("▶ Play")
        self.btn_play.setStyleSheet(self._button_style("#00e676"))
        self.btn_play.clicked.connect(self.play_recording)
        btn_layout.addWidget(self.btn_play)

        vbox.addLayout(btn_layout)

        # Status label
        self.status_label = QtWidgets.QLabel("Idle")
        self.status_label.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
        self.status_label.setStyleSheet("font-size: 16px; color: gray;")
        vbox.addWidget(self.status_label)

        # Timer for waveform updates
        self.timer = QtCore.QTimer()
        self.timer.timeout.connect(self.update_waveform_from_queue)
        self.timer.start(30)

    def _button_style(self, color):
        return f"""
            QPushButton {{
                background-color: {color};
                border: none;
                border-radius: 10px;
                padding: 10px;
                font-size: 16px;
                color: white;
            }}
            QPushButton:hover {{
                background-color: {color}CC;
            }}
        """

    def audio_callback(self, indata, frames, time, status):
        if status:
            print(status, file=sys.stderr)
        q.put(indata.copy())
        self.frames.append(indata.copy())

    def toggle_recording(self):
        if not self.is_recording:
            self.start_recording()
        else:
            self.stop_recording()

    def start_recording(self):
        self.frames = []
        self.is_recording = True
        self.status_label.setText("Recording...")
        self.stream = sd.InputStream(samplerate=SAMPLE_RATE, channels=CHANNELS, dtype='float32',
                                     callback=self.audio_callback)
        self.stream.start()

    def stop_recording(self):
        if self.is_recording:
            self.is_recording = False
            self.status_label.setText("Stopped")
            self.stream.stop()
            self.stream.close()

            if self.frames:
                data = np.concatenate(self.frames, axis=0)
                sf.write(OUTPUT_FILE, data, SAMPLE_RATE)
                self.status_label.setText(f"Saved to {OUTPUT_FILE}")

    def play_recording(self):
        try:
            data, rate = sf.read(OUTPUT_FILE, dtype='float32')
            sd.play(data, rate)
            sd.wait()
        except FileNotFoundError:
            self.status_label.setText("No recording found")

    def update_waveform_from_queue(self):
        while not q.empty():
            chunk = q.get()
            self.waveform.update_waveform(chunk)


def main():
    app = QtWidgets.QApplication(sys.argv)
    window = RecorderApp()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
