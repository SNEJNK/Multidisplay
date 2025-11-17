import os
import time
import json
import subprocess
import sys
import threading
from pathlib import Path
import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext, filedialog
import serial
import psutil
import serial.tools.list_ports
from threading import Lock
import pyautogui
from PIL import Image, ImageTk
import tempfile

class RoundedButton(tk.Canvas):
    def __init__(self, parent, text, command, bg_color, fg_color='white', 
                 width=100, height=30, corner_radius=8, font=('Arial', 9, 'bold')):
        super().__init__(parent, width=width, height=height, 
                        bg=parent.cget('bg'), highlightthickness=0)
        
        self.command = command
        self.bg_color = bg_color
        self.fg_color = fg_color
        self.width = width
        self.height = height
        self.corner_radius = corner_radius
        self.font = font
        self.text = text
        
        # Создаем прямоугольник с закругленными краями
        self.rect = self.create_rounded_rect(2, 2, width-2, height-2, 
                                           radius=corner_radius, 
                                           fill=bg_color, outline=bg_color)
        
        # Добавляем текст
        self.text_id = self.create_text(width//2, height//2, text=text,
                                      fill=fg_color, font=font)
        
        # Привязываем события
        self.bind("<Button-1>", self._on_click)
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        
        self.original_color = bg_color
        self.is_enabled = True
    
    def create_rounded_rect(self, x1, y1, x2, y2, radius=10, **kwargs):
        points = [
            x1 + radius, y1,
            x2 - radius, y1,
            x2, y1,
            x2, y1 + radius,
            x2, y2 - radius,
            x2, y2,
            x2 - radius, y2,
            x1 + radius, y2,
            x1, y2,
            x1, y2 - radius,
            x1, y1 + radius,
            x1, y1
        ]
        return self.create_polygon(points, smooth=True, **kwargs)
    
    def _on_click(self, event):
        if self.is_enabled:
            self.command()
    
    def _on_enter(self, event):
        if self.is_enabled:
            self.itemconfig(self.rect, fill=self.lighten_color(self.bg_color))
    
    def _on_leave(self, event):
        if self.is_enabled:
            self.itemconfig(self.rect, fill=self.original_color)
    
    def lighten_color(self, color):
        if color == '#00BFFF':
            return '#40D3FF'
        elif color == '#444444':
            return '#666666'
        elif color == '#FFA500':
            return '#FFB733'
        elif color == '#666666':
            return '#888888'
        elif color == '#0078D7':
            return '#0098FF'
        elif color == '#107C10':
            return '#129C12'
        elif color == '#D13438':
            return '#E14448'
        elif color == '#FF8C00':
            return '#FF9C20'
        else:
            return color
    
    def set_color(self, bg_color, fg_color=None):
        self.bg_color = bg_color
        self.original_color = bg_color
        self.itemconfig(self.rect, fill=bg_color, outline=bg_color)
        if fg_color:
            self.fg_color = fg_color
            self.itemconfig(self.text_id, fill=fg_color)
    
    def update_colors(self, bg_color, fg_color=None):
        """Обновляет цвета кнопки при смене темы"""
        self.set_color(bg_color, fg_color)
    
    def set_enabled(self, enabled):
        """Включает или отключает кнопку"""
        self.is_enabled = enabled
        if enabled:
            self.set_color(self.original_color)
            self.itemconfig(self.text_id, fill=self.fg_color)
        else:
            self.set_color('#666666')
            self.itemconfig(self.text_id, fill='#999999')

class ModernCard(tk.Frame):
    def __init__(self, parent, title, **kwargs):
        bg = kwargs.pop('bg', '#2d2d2d')
        border_color = kwargs.pop('border_color', '#1e1e1e')
        super().__init__(parent, bg=border_color, **kwargs)
        
        self.border_color = border_color
        self.bg_color = bg
        
        self.outer_frame = tk.Frame(self, bg=border_color, padx=2, pady=2)
        self.outer_frame.pack(fill='both', expand=True)
        
        self.inner_frame = tk.Frame(self.outer_frame, bg=bg, padx=15, pady=10)
        self.inner_frame.pack(fill='both', expand=True, padx=1, pady=1)
        
        if title:
            # Разбиваем заголовок на несколько строк если нужно
            title_lines = title.split(' ')
            if len(title_lines) > 2:
                # Формируем многострочный заголовок
                lines = []
                current_line = []
                for word in title_lines:
                    current_line.append(word)
                    if len(' '.join(current_line)) > 15:  # Примерное ограничение по длине
                        lines.append(' '.join(current_line))
                        current_line = []
                if current_line:
                    lines.append(' '.join(current_line))
                title = '\n'.join(lines)
            
            self.title_label = tk.Label(self.inner_frame, text=title, 
                                     bg=bg, fg='#4FC3F7', 
                                     font=('Arial', 11, 'bold'), justify='center')
            self.title_label.pack(anchor='center', pady=(0, 8))
    
    def update_colors(self, bg_color, title_color, border_color):
        """Обновляет цвета карточки"""
        self.configure(bg=border_color)
        self.outer_frame.configure(bg=border_color)
        self.inner_frame.configure(bg=bg_color)
        if hasattr(self, 'title_label'):
            self.title_label.configure(bg=bg_color, fg=title_color)

class CompactConsole:
    def __init__(self, parent, bg_color, fg_color, height=15):
        self.parent = parent
        self.bg_color = bg_color
        self.fg_color = fg_color
        self.height = height
        
        # Создаем основной фрейм для консоли
        self.frame = tk.Frame(parent, bg=bg_color)
        
        # Создаем текстовое поле с фиксированной высотой
        self.text_widget = tk.Text(
            self.frame,
            height=height,
            bg=bg_color,
            fg=fg_color,
            insertbackground=fg_color,
            font=('Consolas', 9),
            relief='flat',
            padx=8,
            pady=8,
            wrap=tk.WORD,
            state='disabled'
        )
        
        # Создаем скроллбар
        self.scrollbar = tk.Scrollbar(
            self.frame,
            orient='vertical',
            command=self.text_widget.yview
        )
        self.text_widget.configure(yscrollcommand=self.scrollbar.set)
        
        # Упаковываем элементы
        self.text_widget.pack(side='left', fill='both', expand=True)
        self.scrollbar.pack(side='right', fill='y')
    
    def pack(self, **kwargs):
        self.frame.pack(**kwargs)
    
    def pack_forget(self):
        self.frame.pack_forget()
    
    def log(self, message):
        self.text_widget.configure(state='normal')
        self.text_widget.insert(tk.END, f"{time.strftime('%H:%M:%S')} - {message}\n")
        self.text_widget.see(tk.END)
        
        # Ограничиваем количество строк для предотвращения утечек памяти
        lines = int(self.text_widget.index('end-1c').split('.')[0])
        if lines > 1000:
            self.text_widget.configure(state='normal')
            self.text_widget.delete('1.0', f'{lines-800}.0')
            self.text_widget.configure(state='disabled')
    
    def clear(self):
        self.text_widget.configure(state='normal')
        self.text_widget.delete('1.0', tk.END)
        self.text_widget.configure(state='disabled')

class MediaController:
    def __init__(self):
        self.current_layout = "right"
        self.layouts = {
            "left": {
                "VOLUME_UP": "VOLUME_DOWN",
                "VOLUME_DOWN": "VOLUME_UP", 
                "PREV_TRACK": "NEXT_TRACK",
                "NEXT_TRACK": "PREV_TRACK",
                "PLAY_PAUSE": "PLAY_PAUSE"
            },
            "top": {
                "VOLUME_UP": "PREV_TRACK",
                "VOLUME_DOWN": "NEXT_TRACK", 
                "PREV_TRACK": "VOLUME_DOWN",
                "NEXT_TRACK": "VOLUME_UP",
                "PLAY_PAUSE": "PLAY_PAUSE"
            },
            "bottom": {
                "VOLUME_UP": "NEXT_TRACK",
                "VOLUME_DOWN": "PREV_TRACK", 
                "PREV_TRACK": "VOLUME_UP",
                "NEXT_TRACK": "VOLUME_DOWN",
                "PLAY_PAUSE": "PLAY_PAUSE"
            },
            "right": {
                "VOLUME_UP": "VOLUME_UP",
                "VOLUME_DOWN": "VOLUME_DOWN", 
                "PREV_TRACK": "PREV_TRACK",
                "NEXT_TRACK": "NEXT_TRACK",
                "PLAY_PAUSE": "PLAY_PAUSE"
            }
        }
    
    def set_layout(self, layout_name):
        if layout_name in self.layouts:
            self.current_layout = layout_name
            return True
        return False
    
    def get_current_layout(self):
        return self.layouts[self.current_layout]
    
    def get_layout_description(self):
        return "Стандартная раскладка"
    
    def handle_command(self, command):
        layout = self.get_current_layout()
        transformed_command = layout.get(command, command)
        
        if transformed_command == "VOLUME_UP":
            pyautogui.press("volumeup")
            return f"🔊 Громкость +"
        elif transformed_command == "VOLUME_DOWN":
            pyautogui.press("volumedown")
            return f"🔉 Громкость -"
        elif transformed_command == "PLAY_PAUSE":
            pyautogui.press("playpause")
            return f"⏯️ Пауза/Плей"
        elif transformed_command == "PREV_TRACK":
            pyautogui.press("prevtrack")
            return f"⏮️ Пред. трек"
        elif transformed_command == "NEXT_TRACK":
            pyautogui.press("nexttrack")
            return f"⏭️ След. трек"
        else:
            return None

class SystemMonitor:
    def __init__(self):
        self.cpu_usage = 0
        self.ram_usage = 0
        self.gpu_usage = 0
        self.gpu_temp = 0
        self.last_update = 0
        self.update_interval = 3
        self.lock = Lock()
        self.gpu_available = False
        self.check_gpu_availability()

    def check_gpu_availability(self):
        try:
            gpu_info = self.get_gpu_info_safe()
            if gpu_info[0] > 0 or gpu_info[1] > 0:
                self.gpu_available = True
                print("✅ GPU мониторинг доступен")
            else:
                self.gpu_available = False
                print("⚠️ GPU мониторинг недоступен")
        except Exception as e:
            print(f"⚠️ Ошибка проверки GPU: {e}")
            self.gpu_available = False

    def get_gpu_info_safe(self):
        gpu_usage = 0
        gpu_temp = 0
        try:
            gpu_usage, gpu_temp = self.get_gpu_info_nvidia_smi_hidden()
            if gpu_usage == 0 and gpu_temp == 0:
                gpu_usage, gpu_temp = self.get_gpu_info_wmi_hidden()
        except Exception as e:
            print(f"⚠️ Ошибка получения GPU информации: {e}")
        return gpu_usage, gpu_temp

    def get_gpu_info_nvidia_smi_hidden(self):
        gpu_usage = 0
        gpu_temp = 0
        try:
            startupinfo = subprocess.STARTUPINFO()
            startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            startupinfo.wShowWindow = 0
            
            result = subprocess.run([
                "nvidia-smi", 
                "--query-gpu=utilization.gpu,temperature.gpu",
                "--format=csv,noheader,nounits"
            ], capture_output=True, text=True, timeout=10, startupinfo=startupinfo)
            
            if result.returncode == 0:
                lines = result.stdout.strip().split('\n')
                for line in lines:
                    if ',' in line:
                        parts = line.split(',')
                        if len(parts) >= 2:
                            usage_str = parts[0].strip()
                            temp_str = parts[1].strip()
                            if usage_str and usage_str != 'N/A':
                                gpu_usage = int(float(usage_str))
                            if temp_str and temp_str != 'N/A':
                                gpu_temp = int(float(temp_str))
                            break
        except:
            pass
        return gpu_usage, gpu_temp

    def get_gpu_info_wmi_hidden(self):
        gpu_usage = 0
        gpu_temp = 0
        try:
            import wmi
            c = wmi.WMI()
            for gpu in c.Win32_VideoController():
                if hasattr(gpu, 'LoadPercentage') and gpu.LoadPercentage is not None:
                    usage = gpu.LoadPercentage
                    if usage and usage > 0:
                        gpu_usage = int(usage)
                        break
            try:
                for sensor in c.Win32_TemperatureProbe():
                    if sensor.Name and any(keyword in sensor.Name.lower() for keyword in ['gpu', 'video', 'graphics']):
                        if sensor.CurrentReading is not None:
                            temp = sensor.CurrentReading
                            if temp and temp > 0:
                                gpu_temp = int(temp)
                                break
            except:
                pass
        except:
            pass
        return gpu_usage, gpu_temp

    def get_gpu_info_approximate(self):
        cpu_load = psutil.cpu_percent(interval=0.1)
        if cpu_load > 70:
            gpu_usage = min(100, cpu_load * 0.9 + 10)
        elif cpu_load > 30:
            gpu_usage = min(100, cpu_load * 0.7 + 15)
        else:
            gpu_usage = min(100, cpu_load * 0.5)
        
        if gpu_usage > 80:
            gpu_temp = 70 + (gpu_usage - 80) * 0.3
        elif gpu_usage > 50:
            gpu_temp = 50 + (gpu_usage - 50) * 0.4
        elif gpu_usage > 20:
            gpu_temp = 35 + (gpu_usage - 20) * 0.5
        else:
            gpu_temp = 30 + gpu_usage * 0.25
            
        gpu_usage = int(round(gpu_usage))
        gpu_temp = int(round(gpu_temp))
        return gpu_usage, gpu_temp

    def get_gpu_info(self):
        gpu_usage = 0
        gpu_temp = 0
        if self.gpu_available:
            gpu_usage, gpu_temp = self.get_gpu_info_safe()
        
        if gpu_usage == 0 and gpu_temp == 0:
            gpu_usage, gpu_temp = self.get_gpu_info_approximate()
        else:
            if gpu_usage < 0 or gpu_usage > 100:
                gpu_usage = 0
            if gpu_temp < 0 or gpu_temp > 120:
                gpu_temp = 0
            if gpu_usage == 0 or gpu_temp == 0:
                gpu_usage, gpu_temp = self.get_gpu_info_approximate()
        return gpu_usage, gpu_temp

    def get_system_info(self):
        with self.lock:
            current_time = time.time()
            if current_time - self.last_update < self.update_interval:
                return {
                    'cpu': self.cpu_usage,
                    'ram': self.ram_usage,
                    'gpu': self.gpu_usage,
                    'temp': self.gpu_temp
                }
            try:
                self.cpu_usage = int(round(psutil.cpu_percent(interval=0.1)))
                ram = psutil.virtual_memory()
                self.ram_usage = int(round(ram.percent))
                self.gpu_usage, self.gpu_temp = self.get_gpu_info()
            except Exception as e:
                print(f"❌ Ошибка получения системной информации: {e}")
                self.cpu_usage = 0
                self.ram_usage = 0
                self.gpu_usage = 0
                self.gpu_temp = 0
            self.last_update = current_time
            return {
                'cpu': self.cpu_usage,
                'ram': self.ram_usage,
                'gpu': self.gpu_usage,
                'temp': self.gpu_temp
            }

class ImageSender:
    def __init__(self, arduino_monitor):
        self.arduino_monitor = arduino_monitor
        self.current_image_path = None
        self.current_image = None
        self.preview_image = None
        self.is_sending_image = False
        self.stop_sending = False
        self.auto_load_enabled = False
        self.auto_load_path = None
        self.auto_load_on_startup = False
        self.auto_load_thread = None
        self.auto_load_running = False
        self.arduino_ready_received = False
        self.image_sending_enabled = False  # ⚡ Флаг разрешения отправки изображений
        self.start_time = time.time()  # ⚡ Время запуска программы
        
    def check_sending_allowed(self):
        """Проверяет, можно ли отправлять изображения (прошло ли 30 секунд)"""
        elapsed_time = time.time() - self.start_time
        if elapsed_time < 30:
            remaining = 30 - int(elapsed_time)
            self.arduino_monitor.log(f"⏳ Отправка изображений будет доступна через {remaining} секунд")
            return False
        return True
    
    def enable_image_sending(self):
        """Включает возможность отправки изображений"""
        self.image_sending_enabled = True
        self.arduino_monitor.log("✅ Отправка изображений разрешена")
        # Обновляем состояние кнопок
        self.arduino_monitor.set_image_buttons_state(True)
    
    def load_image(self, filepath=None):
        """Загрузка изображения через диалоговое окно или по указанному пути"""
        if not filepath:
            filetypes = [
                ('Image files', '*.png *.jpg *.jpeg *.bmp *.gif'),
                ('All files', '*.*')
            ]
            
            filepath = filedialog.askopenfilename(
                title="Выберите изображение",
                filetypes=filetypes
            )
        
        if filepath:
            try:
                # Загружаем и обрабатываем изображение
                self.current_image_path = filepath
                self.current_image = Image.open(filepath)
                
                # Создаем предпросмотр с увеличенным размером
                preview_size = (320, 213)  # Увеличенный размер для большего предпросмотра
                preview = self.current_image.copy()
                
                # Растягиваем до размеров предпросмотра с сохранением пропорций
                preview = preview.resize(preview_size, Image.Resampling.LANCZOS)
                self.preview_image = ImageTk.PhotoImage(preview)
                
                # Обновляем предпросмотр в GUI
                if hasattr(self.arduino_monitor, 'preview_label'):
                    self.arduino_monitor.preview_label.configure(
                        image=self.preview_image, 
                        text="",  # Убираем текст
                        width=320,  # Увеличенная ширина
                        height=213  # Увеличенная высота
                    )
                    self.arduino_monitor.preview_label.image = self.preview_image
                
                self.arduino_monitor.log(f"🖼️ Загружено изображение: {os.path.basename(filepath)}")
                self.arduino_monitor.log(f"📐 Размер: {self.current_image.size[0]}x{self.current_image.size[1]}")
                self.arduino_monitor.log(f"📏 Предпросмотр: {preview_size[0]}x{preview_size[1]} (пропорционально 480x320)")
                
                return True
                
            except Exception as e:
                messagebox.showerror("Ошибка", f"Не удалось загрузить изображение: {e}")
                self.arduino_monitor.log(f"❌ Ошибка загрузки изображения: {e}")
                return False
        
        return False
    
    def set_auto_load(self, enabled, filepath=None, on_startup=False):
        """Настройка автозагрузки изображения"""
        self.auto_load_enabled = enabled
        self.auto_load_path = filepath
        self.auto_load_on_startup = on_startup
        
        if enabled and filepath:
            self.start_auto_load()
        else:
            self.stop_auto_load()
    
    def start_auto_load(self):
        """Запуск автоматической загрузки изображения"""
        if self.auto_load_running:
            return
            
        if not self.auto_load_path or not os.path.exists(self.auto_load_path):
            self.arduino_monitor.log("❌ Путь для автозагрузки не указан или файл не существует")
            return
        
        self.auto_load_running = True
        self.auto_load_thread = threading.Thread(target=self._auto_load_worker, daemon=True)
        self.auto_load_thread.start()
        self.arduino_monitor.log(f"🔄 Автозагрузка запущена: {self.auto_load_path}")
    
    def stop_auto_load(self):
        """Остановка автоматической загрузки изображения"""
        self.auto_load_running = False
        if self.auto_load_thread and self.auto_load_thread.is_alive():
            self.auto_load_thread.join(timeout=1.0)
        self.arduino_monitor.log("⏹️ Автозагрузка остановлена")
    
    def _auto_load_worker(self):
        """Рабочий процесс автозагрузки"""
        # Если включена автозагрузка при запуске, ждем 30 секунд
        if self.auto_load_on_startup:
            self.arduino_monitor.log("⏳ Ожидание 30 секунд перед автозагрузкой...")
            for i in range(30, 0, -1):
                if not self.auto_load_running:
                    return
                if i % 5 == 0:  # Логируем каждые 5 секунд
                    self.arduino_monitor.log(f"⏱️ До автозагрузки: {i} секунд")
                time.sleep(1)
        
        # Выполняем автозагрузку
        self.arduino_monitor.log("🚀 Выполняем автозагрузку...")
        if os.path.exists(self.auto_load_path):
            if self.load_image(self.auto_load_path):
                self.arduino_monitor.log("✅ Автозагрузка выполнена успешно")
                
                # Автоматически отправляем изображение на Arduino
                self.arduino_monitor.log("📤 Автоматически отправляем изображение на Arduino...")
                self.send_image_to_arduino()
            else:
                self.arduino_monitor.log("❌ Ошибка автозагрузки изображения")
        else:
            self.arduino_monitor.log("❌ Файл для автозагрузки не найден")
    
    def resize_to_480x320(self, image):
        """Растягивает изображение до 480x320"""
        original_size = image.size
        self.arduino_monitor.log(f"📏 Исходный размер: {original_size[0]}x{original_size[1]}")
        
        resized_image = image.resize((480, 320), Image.Resampling.LANCZOS)
        self.arduino_monitor.log("📏 Растянуто до: 480x320")
        return resized_image

    def wait_for_arduino_response(self, expected_response, timeout=30):
        """Ждет конкретный ответ от Arduino"""
        start_time = time.time()
        while time.time() - start_time < timeout and not self.stop_sending:
            if self.arduino_monitor.ser and self.arduino_monitor.ser.in_waiting > 0:
                line = self.arduino_monitor.ser.readline().decode('utf-8', errors='ignore').strip()
                if line:
                    self.arduino_monitor.log(f"🔍 Arduino: {line}")
                    if expected_response in line:
                        return True
                    elif line.startswith("ERROR:"):
                        error_msg = line.split(":", 1)[1]
                        self.arduino_monitor.log(f"❌ Ошибка Arduino: {error_msg}")
                        return False
            time.sleep(0.1)
        return False

    def send_image_to_arduino(self):
        """Отправка изображения на Arduino с синхронизацией прогресса"""
        # ⚡ ПРОВЕРКА: Запрет отправки в первые 30 секунд
        if not self.check_sending_allowed():
            messagebox.showwarning("Предупреждение", "Отправка изображений будет доступна через 30 секунд после запуска программы")
            return
            
        if not self.current_image:
            messagebox.showwarning("Предупреждение", "Сначала загрузите изображение!")
            return
            
        if not self.arduino_monitor.ser or not self.arduino_monitor.ser.is_open:
            messagebox.showerror("Ошибка", "Arduino не подключена!")
            return
            
        if self.is_sending_image:
            messagebox.showwarning("Предупреждение", "Изображение уже отправляется!")
            return
            
        # Запускаем отправку в отдельном потоке
        self.stop_sending = False
        threading.Thread(target=self._send_image_synchronized, daemon=True).start()
    
    def _send_image_synchronized(self):
        """Основной метод отправки изображения на основе рабочего кода"""
        self.is_sending_image = True
        
        # Блокируем кнопки управления изображениями
        self.arduino_monitor.set_image_buttons_state(False)
        
        # ⚡ ВАЖНО: Останавливаем отправку системной информации СРАЗУ
        self.arduino_monitor.pause_system_monitoring = True
        self.arduino_monitor.log("⏸️ Остановлена отправка системной информации")
        
        # ⚡ ВАЖНО: Останавливаем чтение из порта
        self.arduino_monitor.pause_reading = True
        self.arduino_monitor.log("⏸️ Остановлено чтение из порта")
        
        try:
            self.arduino_monitor.log("=== 🚀 НАЧАЛО ОТПРАВКИ ИЗОБРАЖЕНИЯ (на основе рабочего кода) ===")
            
            # Этап 1: Отправляем команду SEND_IMAGE
            self.arduino_monitor.log("📤 Этап 1: Отправка команды SEND_IMAGE...")
            self.arduino_monitor.ser.write("SEND_IMAGE\n".encode('utf-8'))
            self.arduino_monitor.ser.flush()
            
            # Ждем READY_FOR_IMAGE
            self.arduino_monitor.log("⏳ Ожидаем READY_FOR_IMAGE...")
            if not self.wait_for_arduino_response("READY_FOR_IMAGE"):
                self.arduino_monitor.log("❌ Arduino не готова для приема изображения")
                self.is_sending_image = False
                self.arduino_monitor.pause_system_monitoring = False
                self.arduino_monitor.pause_reading = False
                # Разблокируем кнопки
                self.arduino_monitor.set_image_buttons_state(True)
                return False
            
            # Подготавливаем изображение
            rgb_image = self.current_image.convert('RGB')
            rgb_image = self.resize_to_480x320(rgb_image)
            width, height = rgb_image.size

            self.arduino_monitor.log(f"📊 Подготовлено изображение: {width}x{height}")
            
            # Этап 2: Отправляем размеры изображения (ТОЧНО как в рабочем коде)
            self.arduino_monitor.log(f"📤 Этап 2: Отправка размеров {width}x{height}...")
            
            # ⚡ ВАЖНО: Отправляем РОВНО так же как в рабочем коде
            self.arduino_monitor.ser.write(width.to_bytes(2, 'little'))
            self.arduino_monitor.ser.write(height.to_bytes(2, 'little'))
            self.arduino_monitor.ser.flush()
            
            self.arduino_monitor.log(f"🔢 Байты размеров отправлены (little-endian)")
            
            # Этап 3: Ждем START_DRAWING
            self.arduino_monitor.log("⏳ Этап 3: Ожидаем START_DRAWING...")
            if not self.wait_for_arduino_response("START_DRAWING"):
                self.arduino_monitor.log("❌ Не получен START_DRAWING")
                self.is_sending_image = False
                self.arduino_monitor.pause_system_monitoring = False
                self.arduino_monitor.pause_reading = False
                # Разблокируем кнопки
                self.arduino_monitor.set_image_buttons_state(True)
                return False
            
            # ⭐⭐⭐ КРИТИЧЕСКАЯ ПАУЗА 10 СЕКУНД (как в рабочем коде) ⭐⭐⭐
            self.arduino_monitor.log("⏳ Этап 4: ОЖИДАНИЕ 10 СЕКУНД перед отправкой пикселей...")
            for i in range(10, 0, -1):
                if self.stop_sending:
                    self.arduino_monitor.log("⏹️ Отправка прервана во время ожидания")
                    self.is_sending_image = False
                    self.arduino_monitor.pause_system_monitoring = False
                    self.arduino_monitor.pause_reading = False
                    # Разблокируем кнопки
                    self.arduino_monitor.set_image_buttons_state(True)
                    return False
                self.arduino_monitor.log(f"⏱️ Ожидание... {i} секунд")
                time.sleep(1)
            
            # Этап 4: Отправка пикселей (ТОЧНО как в рабочем коде)
            self.arduino_monitor.log("🎨 Этап 4: Начинаем отправку пикселей...")
            
            total_pixels = width * height
            sent_pixels = 0
            last_reported_progress = -1
            
            # Переменные для отслеживания прогресса Arduino
            arduino_progress = 0
            
            for y in range(height):
                if self.stop_sending:
                    break
                    
                # Подготавливаем данные для строки (ТОЧНО как в рабочем коде)
                row_data = bytearray()
                for x in range(width):
                    r, g, b = rgb_image.getpixel((x, y))
                    color = self.rgb_to_rgb565(r, g, b)
                    # Little-endian как в рабочем коде
                    row_data.extend(color.to_bytes(2, 'little'))
                    sent_pixels += 1
                
                # Отправляем всю строку
                self.arduino_monitor.ser.write(row_data)
                self.arduino_monitor.ser.flush()
                
                # Вычисляем прогресс отправки
                python_progress = (sent_pixels * 100) // total_pixels
                
                # Ждем пока Arduino догонит (синхронизация как в рабочем коде)
                target_arduino_progress = python_progress - 5  # Допускаем отставание на 5%
                while arduino_progress < target_arduino_progress:
                    # Проверяем прогресс от Arduino
                    if (self.arduino_monitor.ser and 
                        self.arduino_monitor.ser.in_waiting > 0 and 
                        not self.stop_sending):
                        line = self.arduino_monitor.ser.readline().decode('utf-8', errors='ignore').strip()
                        if line:
                            if line.startswith("PROGRESS:"):
                                try:
                                    arduino_progress = int(line.split(":")[1])
                                    self.arduino_monitor.log(f"📊 Прогресс Arduino: {arduino_progress}%")
                                except ValueError:
                                    pass
                            elif line == "IMAGE_COMPLETE":
                                self.arduino_monitor.log("✅ IMAGE_COMPLETE получен!")
                                self.is_sending_image = False
                                self.arduino_monitor.pause_system_monitoring = False
                                self.arduino_monitor.pause_reading = False
                                # Разблокируем кнопки
                                self.arduino_monitor.set_image_buttons_state(True)
                                self.arduino_monitor.log("=== 🎉 ИЗОБРАЖЕНИЕ УСПЕШНО ОТПРАВЛЕНО ===")
                                return True
                            elif line.startswith("ERROR:"):
                                error_msg = line.split(":", 1)[1]
                                self.arduino_monitor.log(f"❌ Ошибка Arduino: {error_msg}")
                                self.is_sending_image = False
                                self.arduino_monitor.pause_system_monitoring = False
                                self.arduino_monitor.pause_reading = False
                                # Разблокируем кнопки
                                self.arduino_monitor.set_image_buttons_state(True)
                                return False
                            else:
                                self.arduino_monitor.log(f"🔍 Arduino: {line}")
                    time.sleep(0.01)
                
                # Отображаем синхронизированный прогресс
                if python_progress != last_reported_progress and python_progress % 5 == 0:
                    self.arduino_monitor.log(f"🔄 Синхронизированный прогресс: Python {python_progress}% | Arduino {arduino_progress}%")
                    last_reported_progress = python_progress
            
            if self.stop_sending:
                self.arduino_monitor.log("⏹️ Отправка изображения прервана")
                self.is_sending_image = False
                self.arduino_monitor.pause_system_monitoring = False
                self.arduino_monitor.pause_reading = False
                # Разблокируем кнопки
                self.arduino_monitor.set_image_buttons_state(True)
                return False
            
            # Этап 5: Завершение - ждем окончательного подтверждения
            self.arduino_monitor.log("⏳ Этап 5: Ожидаем завершения обработки Arduino...")
            
            # Ждем пока Arduino достигнет хотя бы 95%
            wait_start = time.time()
            while arduino_progress < 95 and (time.time() - wait_start) < 30 and not self.stop_sending:
                if self.arduino_monitor.ser and self.arduino_monitor.ser.in_waiting > 0:
                    line = self.arduino_monitor.ser.readline().decode('utf-8', errors='ignore').strip()
                    if line:
                        if line.startswith("PROGRESS:"):
                            try:
                                arduino_progress = int(line.split(":")[1])
                                self.arduino_monitor.log(f"📊 Финальный прогресс Arduino: {arbuino_progress}%")
                            except ValueError:
                                pass
                        elif line == "IMAGE_COMPLETE":
                            self.arduino_monitor.log("✅ IMAGE_COMPLETE получен!")
                            self.is_sending_image = False
                            self.arduino_monitor.pause_system_monitoring = False
                            self.arduino_monitor.pause_reading = False
                            # Разблокируем кнопки
                            self.arduino_monitor.set_image_buttons_state(True)
                            self.arduino_monitor.log("=== 🎉 ИЗОБРАЖЕНИЕ УСПЕШНО ОТПРАВЛЕНО ===")
                            return True
                time.sleep(0.1)
            
            # Финальная проверка IMAGE_COMPLETE
            self.arduino_monitor.log("⏳ Проверяем окончательное подтверждение...")
            if self.wait_for_arduino_response("IMAGE_COMPLETE", timeout=10):
                self.arduino_monitor.log("✅ IMAGE_COMPLETE получен!")
                self.is_sending_image = False
                self.arduino_monitor.pause_system_monitoring = False
                self.arduino_monitor.pause_reading = False
                # Разблокируем кнопки
                self.arduino_monitor.set_image_buttons_state(True)
                self.arduino_monitor.log("=== 🎉 ИЗОБРАЖЕНИЕ УСПЕШНО ОТПРАВЛЕНО ===")
                return True
            else:
                self.arduino_monitor.log("⚠️ IMAGE_COMPLETE не получен, но передача завершена")
                self.is_sending_image = False
                self.arduino_monitor.pause_system_monitoring = False
                self.arduino_monitor.pause_reading = False
                # Разблокируем кнопки
                self.arduino_monitor.set_image_buttons_state(True)
                self.arduino_monitor.log("=== ⚠️ ПЕРЕДАЧА ЗАВЕРШЕНА БЕЗ ПОДТВЕРЖДЕНИЯ ===")
                return True
                
        except Exception as e:
            self.arduino_monitor.log(f"❌ Критическая ошибка отправки изображения: {e}")
            self.is_sending_image = False
            self.arduino_monitor.pause_system_monitoring = False
            self.arduino_monitor.pause_reading = False
            # Разблокируем кнопки
            self.arduino_monitor.set_image_buttons_state(True)
            return False
        finally:
            self.is_sending_image = False
            # Гарантируем, что системный мониторинг будет возобновлен
            self.arduino_monitor.pause_system_monitoring = False
            self.arduino_monitor.pause_reading = False
    
    def rgb_to_rgb565(self, r, g, b):
        """Конвертация RGB в RGB565"""
        return ((r & 0xF8) << 8) | ((g & 0xFC) << 3) | (b >> 3)
    
    def reset_to_system_info(self):
        """Возврат к системной информации"""
        if not self.arduino_monitor.ser or not self.arduino_monitor.ser.is_open:
            messagebox.showerror("Ошибка", "Arduino не подключена!")
            return
            
        try:
            self.arduino_monitor.ser.write("DISPLAY_RESET\n".encode('utf-8'))
            self.arduino_monitor.ser.flush()
            self.arduino_monitor.log("🔄 Запрос на возврат к системной информации...")
        except Exception as e:
            self.arduino_monitor.log(f"❌ Ошибка отправки команды сброса: {e}")
    
    def stop_image_sending(self):
        """Остановка отправки изображения"""
        if self.is_sending_image:
            self.stop_sending = True
            self.arduino_monitor.log("⏹️ Остановка отправки изображения...")

class ArduinoSystemMonitor:
    def __init__(self, root):
        self.root = root
        self.root.title("Системные показатели")
        self.root.geometry("900x750")
        
        self.base_dir = os.path.dirname(os.path.abspath(__file__))
        self.config_file = os.path.join(self.base_dir, "arduino_config.json")
        self.current_port = None
        self.ser = None
        self.is_running = True
        self.system_monitor = SystemMonitor()
        self.media_controller = MediaController()
        self.image_sender = ImageSender(self)
        self.port_var = tk.StringVar()
        self.config = self.load_config()
        self.read_thread = None
        self.monitor_thread = None
        self.stop_threads = False
        
        # ⚡ ВАЖНО: Флаг для остановки системного мониторинга
        self.pause_system_monitoring = False
        # ⚡ ВАЖНО: Флаг для остановки чтения из порта
        self.pause_reading = False
        
        # Только темная тема
        self.dark_theme = True
        
        # Настройки автозагрузки
        self.auto_load_enabled = self.config.get("auto_load_enabled", False)
        self.auto_load_path = self.config.get("auto_load_path", "")
        self.auto_load_on_startup = self.config.get("auto_load_on_startup", False)
        self.start_with_windows = self.config.get("start_with_windows", False)
        self.start_minimized = self.config.get("start_minimized", False)
        
        # Переменные для работы с треем
        self.tray_icon = None
        self.is_minimized_to_tray = False
        
        self.set_theme()
        self.root.minsize(900, 750)
        self.root.option_add('*tearOff', False)
        
        # Переменные для сохранения состояния
        self.auto_status_text = "🔍 Автопоиск Arduino..."
        self.auto_status_color = 'text_primary'
        self.arduino_status_text = "🔴 Не подключено"
        self.arduino_status_color = 'error'
        
        # Создаем консоль для использования в настройках
        self.console_widget = None
        
        self.setup_gui()
        self.setup_tray_icon()
        self.update_status()
        self.root.after(1000, self.auto_detect_arduino)
        
        if self.config["auto_connect"]:
            self.root.after(2000, self.start_auto_connect)
        
        # Настраиваем автозагрузку если она включена
        if self.auto_load_enabled and self.auto_load_path:
            self.image_sender.set_auto_load(True, self.auto_load_path, self.auto_load_on_startup)
            self.log(f"🚀 Автозагрузка настроена: {self.auto_load_path}")
        
        # Настраиваем автозапуск с Windows
        self.setup_windows_autostart()
        
        # Запускаем в свернутом виде если нужно
        if self.start_minimized:
            self.root.after(1000, self.minimize_to_tray)
        
        # ⚡ Запускаем таймер для включения отправки изображений через 30 секунд
        self.root.after(30000, self.enable_image_sending)
        
        self.start_background_monitoring()

    def enable_image_sending(self):
        """Включает возможность отправки изображений через 30 секунд"""
        self.image_sender.enable_image_sending()

    def setup_tray_icon(self):
        """Настройка иконки в трее"""
        try:
            import pystray
            from pystray import MenuItem as item
            from PIL import Image, ImageDraw
            
            # Создаем изображение для иконки трея
            def create_image():
                # Создаем изображение 64x64
                image = Image.new('RGB', (64, 64), color='#1a1a1a')
                dc = ImageDraw.Draw(image)
                # Рисуем простую иконку
                dc.rectangle([16, 16, 48, 48], fill='#00BFFF')
                dc.rectangle([20, 20, 44, 44], fill='#1a1a1a')
                return image
            
            # Меню для иконки трея
            menu = pystray.Menu(
                item('Показать', self.restore_from_tray),
                item('Выход', self.quit_application)
            )
            
            # Создаем иконку трея
            self.tray_icon = pystray.Icon(
                "arduino_monitor",
                create_image(),
                "Arduino Monitor",
                menu
            )
            
        except ImportError:
            self.log("⚠️ Библиотека pystray не установлена. Запуск в трее невозможен.")
            self.log("💡 Установите: pip install pystray")

    def minimize_to_tray(self):
        """Сворачивание в трей"""
        if self.tray_icon:
            self.root.withdraw()
            self.is_minimized_to_tray = True
            # Запускаем иконку трея в отдельном потоке
            threading.Thread(target=self.tray_icon.run, daemon=True).start()
            self.log("🔽 Приложение свернуто в трей")

    def restore_from_tray(self, icon=None, item=None):
        """Восстановление из трея"""
        if self.tray_icon:
            self.tray_icon.stop()
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()
        self.is_minimized_to_tray = False
        self.log("🔼 Приложение восстановлено из трея")

    def quit_application(self, icon=None, item=None):
        """Выход из приложения"""
        if self.tray_icon:
            self.tray_icon.stop()
        self.cleanup()
        self.root.quit()

    def setup_windows_autostart(self):
        """Настройка автозапуска с Windows"""
        if self.start_with_windows:
            try:
                import winreg
                
                # Путь к текущему исполняемому файлу
                if getattr(sys, 'frozen', False):
                    # Если приложение собрано в exe
                    exe_path = sys.executable
                else:
                    # Если запущено как Python скрипт
                    exe_path = sys.executable
                    script_path = os.path.abspath(__file__)
                    exe_path = f'"{exe_path}" "{script_path}"'
                
                # Добавляем флаг для запуска в трее
                if self.start_minimized:
                    exe_path += ' --minimized'
                
                # Открываем ключ автозагрузки
                key = winreg.OpenKey(
                    winreg.HKEY_CURRENT_USER,
                    r"Software\Microsoft\Windows\CurrentVersion\Run",
                    0, winreg.KEY_SET_VALUE
                )
                
                # Добавляем приложение в автозагрузку
                winreg.SetValueEx(key, "ArduinoSystemMonitor", 0, winreg.REG_SZ, exe_path)
                winreg.CloseKey(key)
                
                self.log("✅ Приложение добавлено в автозагрузку Windows")
                
            except Exception as e:
                self.log(f"❌ Ошибка настройки автозагрузки Windows: {e}")
        else:
            # Удаляем из автозагрузки если отключено
            try:
                import winreg
                key = winreg.OpenKey(
                    winreg.HKEY_CURRENT_USER,
                    r"Software\Microsoft\Windows\CurrentVersion\Run",
                    0, winreg.KEY_SET_VALUE
                )
                try:
                    winreg.DeleteValue(key, "ArduinoSystemMonitor")
                    self.log("✅ Приложение удалено из автозагрузки Windows")
                except FileNotFoundError:
                    pass  # Если ключа не было, ничего не делаем
                winreg.CloseKey(key)
            except Exception as e:
                self.log(f"⚠️ Ошибка удаления из автозагрузки Windows: {e}")

    def set_theme(self):
        # Только темная тема
        self.colors = {
            'bg_primary': '#1a1a1a',
            'bg_secondary': '#2d2d2d',
            'bg_card': '#252525',
            'bg_card_border': '#3a3a3a',
            'accent': '#00BFFF',
            'success': '#32CD32',
            'error': '#FF4444',
            'warning': '#FFA500',
            'text_primary': '#FFFFFF',
            'text_secondary': '#CCCCCC',
            'console_bg': '#1a1a1a',
            'console_fg': '#FFFFFF',
            'title_color': '#4FC3F7',
        }
        
        if hasattr(self, 'root'):
            self.root.configure(bg=self.colors['bg_primary'])

    def setup_gui(self):
        # Главный контейнер с отступами по всем краям
        self.main_container = tk.Frame(self.root, bg=self.colors['bg_primary'], padx=20, pady=20)
        self.main_container.pack(fill='both', expand=True)
        
        # Карточка подключения - выровнена по верхнему краю
        self.connection_card = ModernCard(self.main_container, "Подключение к Arduino", 
                                        bg=self.colors['bg_card'], 
                                        border_color=self.colors['bg_card_border'])
        self.connection_card.pack(fill='x', pady=(0, 15))
        
        # Основной фрейм для статуса и кнопок с равномерным распределением
        main_connection_frame = tk.Frame(self.connection_card.inner_frame, bg=self.colors['bg_card'])
        main_connection_frame.pack(fill='x', pady=10)
        
        # Левый фрейм для статуса Arduino
        left_status_frame = tk.Frame(main_connection_frame, bg=self.colors['bg_card'])
        left_status_frame.pack(side='left', fill='y', padx=(0, 20))
        
        # Статус Arduino
        self.arduino_status = tk.Label(left_status_frame, text=self.arduino_status_text, 
                                     bg=self.colors['bg_card'], fg=self.colors[self.arduino_status_color],
                                     font=('Arial', 12, 'bold'))
        self.arduino_status.pack(anchor='w', pady=(0, 5))
        
        # Автостатус
        self.auto_status = tk.Label(left_status_frame, text=self.auto_status_text, 
                                  bg=self.colors['bg_card'], fg=self.colors[self.auto_status_color],
                                  font=('Arial', 9))
        self.auto_status.pack(anchor='w')
        
        # Центральный фрейм для кнопок подключения/отключения
        center_buttons_frame = tk.Frame(main_connection_frame, bg=self.colors['bg_card'])
        center_buttons_frame.pack(side='left', fill='y', padx=20)
        
        # Кнопки подключения/отключения вертикально
        connect_frame = tk.Frame(center_buttons_frame, bg=self.colors['bg_card'])
        connect_frame.pack(pady=5)
        
        self.connect_button = RoundedButton(connect_frame, "🔗 Подключить", self.connect_to_arduino,
                     bg_color=self.colors['accent'], fg_color='white',
                     width=90, height=28, corner_radius=6, font=('Arial', 8, 'bold'))
        self.connect_button.pack(pady=(0, 3))
        
        self.disconnect_button = RoundedButton(connect_frame, "❌ Отключить", self.disconnect_arduino,
                     bg_color=self.colors['error'], fg_color='white',
                     width=90, height=28, corner_radius=6, font=('Arial', 8, 'bold'))
        self.disconnect_button.pack(pady=3)
        
        # Правый фрейм для кнопки настроек
        right_button_frame = tk.Frame(main_connection_frame, bg=self.colors['bg_card'])
        right_button_frame.pack(side='right', fill='y')
        
        # Кнопка настроек
        self.settings_button = RoundedButton(right_button_frame, "⚙️ Настройки", self.show_settings,
                    bg_color='#666666', fg_color='white',
                    width=100, height=30, corner_radius=8, font=('Arial', 9, 'bold'))
        self.settings_button.pack(pady=5)
        
        # Основной контент - используем grid для точного позиционирования
        content_frame = tk.Frame(self.main_container, bg=self.colors['bg_primary'])
        content_frame.pack(fill='both', expand=True, pady=(0, 10))
        
        # Левая колонка - системная информация и управление изображениями
        left_column = tk.Frame(content_frame, bg=self.colors['bg_primary'])
        left_column.pack(side='left', fill='both', expand=True, padx=(0, 15))
        
        # Системная информация
        self.system_card = ModernCard(left_column, "📊 Системная информация", 
                                   bg=self.colors['bg_card'],
                                   border_color=self.colors['bg_card_border'])
        self.system_card.pack(fill='x', pady=(0, 15))
        
        info_frame = tk.Frame(self.system_card.inner_frame, bg=self.colors['bg_card'])
        info_frame.pack(fill='x', pady=8)
        
        system_grid = tk.Frame(info_frame, bg=self.colors['bg_card'])
        system_grid.pack(fill='x')
        
        # Равномерное распределение меток системной информации
        self.cpu_label = tk.Label(system_grid, text="💻 CPU: --%", 
                                bg=self.colors['bg_card'], fg=self.colors['text_primary'],
                                font=('Arial', 11, 'bold'))
        self.cpu_label.grid(row=0, column=0, sticky='ew', padx=(0, 10), pady=3)
        
        self.ram_label = tk.Label(system_grid, text="🧠 RAM: --%", 
                                bg=self.colors['bg_card'], fg=self.colors['text_primary'],
                                font=('Arial', 11, 'bold'))
        self.ram_label.grid(row=0, column=1, sticky='ew', padx=10, pady=3)
        
        self.gpu_label = tk.Label(system_grid, text="🎮 GPU: --%", 
                                bg=self.colors['bg_card'], fg=self.colors['text_primary'],
                                font=('Arial', 11, 'bold'))
        self.gpu_label.grid(row=0, column=2, sticky='ew', padx=10, pady=3)
        
        self.temp_label = tk.Label(system_grid, text="🌡 TEMP: --°C", 
                                 bg=self.colors['bg_card'], fg=self.colors['text_primary'],
                                 font=('Arial', 11, 'bold'))
        self.temp_label.grid(row=0, column=3, sticky='ew', padx=(10, 0), pady=3)
        
        # Настраиваем равномерное распределение колонок
        system_grid.columnconfigure(0, weight=1)
        system_grid.columnconfigure(1, weight=1)
        system_grid.columnconfigure(2, weight=1)
        system_grid.columnconfigure(3, weight=1)
        
        # Блок управления изображениями
        self.image_card = ModernCard(left_column, "🖼️ Управление изображениями", 
                                   bg=self.colors['bg_card'],
                                   border_color=self.colors['bg_card_border'])
        self.image_card.pack(fill='both', expand=True)
        
        image_controls_frame = tk.Frame(self.image_card.inner_frame, bg=self.colors['bg_card'])
        image_controls_frame.pack(fill='both', expand=True, pady=10)
        
        # Кнопки управления изображениями в 2 ряда - ВЫРОВНЕНЫ ПО ЦЕНТРУ
        button_frame = tk.Frame(image_controls_frame, bg=self.colors['bg_card'])
        button_frame.pack(expand=True, pady=5)
        
        # Первый ряд кнопок - равномерное распределение
        first_row = tk.Frame(button_frame, bg=self.colors['bg_card'])
        first_row.pack(pady=2)
        
        self.load_image_button = RoundedButton(first_row, "📁 Загрузить изображение", 
                     self.image_sender.load_image,
                     bg_color=self.colors['accent'], fg_color='white',
                     width=180, height=35, corner_radius=8, font=('Arial', 9, 'bold'))
        self.load_image_button.pack(side='left', padx=5)
        
        self.send_image_button = RoundedButton(first_row, "📤 Отправить на Arduino", 
                     self.image_sender.send_image_to_arduino,
                     bg_color='#FFA500', fg_color='white',
                     width=180, height=35, corner_radius=8, font=('Arial', 9, 'bold'))
        self.send_image_button.pack(side='left', padx=5)
        
        # Второй ряд кнопок - только одна кнопка по центру
        second_row = tk.Frame(button_frame, bg=self.colors['bg_card'])
        second_row.pack(pady=2)
        
        # ⚡ ИЗМЕНЕНО: Одна кнопка по центру вместо двух
        self.reset_display_button = RoundedButton(second_row, "🔄 Вернуть системную информацию", 
                     self.image_sender.reset_to_system_info,
                     bg_color='#32CD32', fg_color='white',
                     width=370, height=35, corner_radius=8, font=('Arial', 9, 'bold'))
        self.reset_display_button.pack(anchor='center')
        
        # Область предпросмотра изображения с увеличенным размером
        preview_frame = tk.Frame(image_controls_frame, bg=self.colors['bg_card'])
        preview_frame.pack(fill='both', expand=True, pady=10)
        
        preview_label = tk.Label(preview_frame, text="", 
                               bg=self.colors['bg_card'], fg=self.colors['text_primary'],
                               font=('Arial', 10, 'bold'))
        preview_label.pack(anchor='w', pady=(0, 5))
        
        # Увеличенный фиксированный контейнер для предпросмотра
        preview_container = tk.Frame(preview_frame, bg=self.colors['bg_secondary'], 
                                   width=320, height=213,  # Увеличенный размер
                                   relief='sunken', bd=1)
        preview_container.pack(pady=5, anchor='center')
        preview_container.pack_propagate(False)  # Запрещаем изменение размера
        
        # Placeholder для изображения с увеличенным размером
        self.preview_label = tk.Label(preview_container, 
                                    text="Изображение не загружено", 
                                    bg=self.colors['bg_secondary'], 
                                    fg=self.colors['text_secondary'],
                                    font=('Arial', 9),
                                    width=40, 
                                    height=13)
        self.preview_label.pack(fill='both', expand=True, padx=2, pady=2)
        
        # Правая колонка - медиа контроллер (растянут во всю высоту)
        right_column = tk.Frame(content_frame, bg=self.colors['bg_primary'], width=300)
        right_column.pack(side='right', fill='both', padx=(15, 0))
        
        self.media_card = ModernCard(right_column, "🎮 Медиа контроллер", 
                                   bg=self.colors['bg_card'],
                                   border_color=self.colors['bg_card_border'])
        self.media_card.pack(fill='both', expand=True)
        
        cross_frame = tk.Frame(self.media_card.inner_frame, bg=self.colors['bg_card'])
        cross_frame.pack(expand=True, pady=20)
        
        # Компактный плюсик с прямоугольными кнопками
        top_row = tk.Frame(cross_frame, bg=self.colors['bg_card'])
        top_row.pack(pady=10)
        
        center_row = tk.Frame(cross_frame, bg=self.colors['bg_card'])
        center_row.pack(pady=10)
        
        bottom_row = tk.Frame(cross_frame, bg=self.colors['bg_card'])
        bottom_row.pack(pady=10)
        
        self.layout_buttons = {}
        
        # Верхняя кнопка "СВЕРХУ"
        is_active_top = ("top" == self.media_controller.current_layout)
        bg_color_top = self.colors['accent'] if is_active_top else '#444444'
        btn_top = RoundedButton(top_row, "СВЕРХУ", 
                               lambda: self.change_layout("top"),
                               bg_color=bg_color_top, fg_color='white',
                               width=80, height=30, corner_radius=8, font=('Arial', 9, 'bold'))
        btn_top.pack(pady=5)
        self.layout_buttons["top"] = btn_top
        
        # Центральный ряд
        is_active_left = ("left" == self.media_controller.current_layout)
        bg_color_left = self.colors['accent'] if is_active_left else '#444444'
        btn_left = RoundedButton(center_row, "СЛЕВА", 
                                lambda: self.change_layout("left"),
                                bg_color=bg_color_left, fg_color='white',
                                width=80, height=30, corner_radius=8, font=('Arial', 9, 'bold'))
        btn_left.pack(side='left', padx=10)
        self.layout_buttons["left"] = btn_left
        
        # Правая кнопка в центральном ряду
        is_active_right = ("right" == self.media_controller.current_layout)
        bg_color_right = self.colors['accent'] if is_active_right else '#444444'
        btn_right = RoundedButton(center_row, "СПРАВА", 
                                 lambda: self.change_layout("right"),
                                 bg_color=bg_color_right, fg_color='white',
                                 width=80, height=30, corner_radius=8, font=('Arial', 9, 'bold'))
        btn_right.pack(side='left', padx=10)
        self.layout_buttons["right"] = btn_right
        
        # Нижняя кнопка "СНИЗУ"
        is_active_bottom = ("bottom" == self.media_controller.current_layout)
        bg_color_bottom = self.colors['accent'] if is_active_bottom else '#444444'
        btn_bottom = RoundedButton(bottom_row, "СНИЗУ", 
                                  lambda: self.change_layout("bottom"),
                                  bg_color=bg_color_bottom, fg_color='white',
                                  width=80, height=30, corner_radius=8, font=('Arial', 9, 'bold'))
        btn_bottom.pack(pady=5)
        self.layout_buttons["bottom"] = btn_bottom
        
        # Убрана строка с описанием раскладки

    def set_image_buttons_state(self, enabled):
        """Включает или отключает кнопки управления изображениями"""
        self.load_image_button.set_enabled(enabled)
        self.send_image_button.set_enabled(enabled)
        self.reset_display_button.set_enabled(enabled)
        
        # Восстанавливаем оригинальные цвета кнопок при включении
        if enabled:
            self.load_image_button.set_color(self.colors['accent'], 'white')
            self.send_image_button.set_color('#FFA500', 'white')
            self.reset_display_button.set_color('#32CD32', 'white')

    def load_config(self):
        default_config = {
            "last_port": None,
            "known_ports": [],
            "auto_connect": True,
            "media_layout": "right",  # Сохраняем раскладку медиа управления
            "auto_load_enabled": False,
            "auto_load_path": "",
            "auto_load_on_startup": False,
            "start_with_windows": False,
            "start_minimized": False
        }
        try:
            if os.path.exists(self.config_file):
                with open(self.config_file, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                    # Обновляем старые конфиги новыми полями
                    for key in default_config:
                        if key not in config:
                            config[key] = default_config[key]
                    
                    # ВАЖНО: Восстанавливаем раскладку медиа управления из конфига
                    if "media_layout" in config and config["media_layout"] in ["left", "top", "right", "bottom"]:
                        self.media_controller.current_layout = config["media_layout"]
                    
                    return config
            else:
                self.save_config(default_config)
                return default_config
        except Exception as e:
            print(f"Ошибка загрузки конфига: {e}")
            return default_config

    def save_config(self, config=None):
        if config is None:
            config = self.config
        # ВАЖНО: Сохраняем текущую раскладку медиа управления
        config["media_layout"] = self.media_controller.current_layout
        config["auto_load_enabled"] = self.auto_load_enabled
        config["auto_load_path"] = self.auto_load_path
        config["auto_load_on_startup"] = self.auto_load_on_startup
        config["start_with_windows"] = self.start_with_windows
        config["start_minimized"] = self.start_minimized
        try:
            with open(self.config_file, 'w', encoding='utf-8') as f:
                json.dump(config, f, indent=2, ensure_ascii=False)
        except Exception as e:
            print(f"Ошибка сохранения конфига: {e}")

    def show_settings(self):
        self.settings_window = tk.Toplevel(self.root)
        self.settings_window.title("Настройки")
        self.settings_window.geometry("700x600")
        self.settings_window.configure(bg=self.colors['bg_primary'])
        self.settings_window.resizable(True, True)
        self.settings_window.transient(self.root)
        self.settings_window.grab_set()
        
        # Центрирование окна
        self.settings_window.update_idletasks()
        x = (self.root.winfo_screenwidth() // 2) - (700 // 2)
        y = (self.root.winfo_screenheight() // 2) - (600 // 2)
        self.settings_window.geometry(f"700x600+{x}+{y}")
        
        # Настраиваем стиль для Notebook
        style = ttk.Style()
        style.theme_use('default')
        
        # Делаем вкладки темными
        style.configure("TNotebook", 
                       background=self.colors['bg_primary'],
                       borderwidth=0)
        style.configure("TNotebook.Tab",
                       background=self.colors['bg_secondary'],  # Темный фон вкладок
                       foreground=self.colors['text_primary'],  # Белый текст
                       padding=[10, 5],
                       focuscolor=self.colors['bg_secondary'])
        style.map("TNotebook.Tab",
                 background=[('selected', self.colors['bg_card']),  # Еще темнее для выбранной
                            ('active', self.colors['bg_card'])],    # Еще темнее при наведении
                 foreground=[('selected', self.colors['text_primary']),
                            ('active', self.colors['text_primary'])])
        
        # Главный контейнер
        main_container = tk.Frame(self.settings_window, bg=self.colors['bg_primary'])
        main_container.pack(fill='both', expand=True, padx=20, pady=20)
        
        # Заголовок по центру
        title_label = tk.Label(main_container, text="Настройки и журнал системы", 
                             bg=self.colors['bg_primary'], fg=self.colors['accent'],
                             font=('Arial', 16, 'bold'))
        title_label.pack(pady=(0, 20))
        
        # Создаем Notebook для вкладок
        notebook = ttk.Notebook(main_container)
        notebook.pack(fill='both', expand=True)
        
        # Вкладка с настройками
        settings_frame = tk.Frame(notebook, bg=self.colors['bg_primary'])
        notebook.add(settings_frame, text="Настройки")
        
        # Вкладка с журналом
        log_frame = tk.Frame(notebook, bg=self.colors['bg_primary'])
        notebook.add(log_frame, text="📝 Журнал системы")
        
        # === НАСТРОЙКИ ===
        settings_container = tk.Frame(settings_frame, bg=self.colors['bg_primary'])
        settings_container.pack(fill='both', expand=True, padx=10, pady=10)
        
        # Настройки автозагрузки изображения
        auto_load_frame = ModernCard(settings_container, "Автозагрузка изображения", 
                                   bg=self.colors['bg_card'],
                                   border_color=self.colors['bg_card_border'])
        auto_load_frame.pack(fill='x', pady=(0, 15))
        
        auto_load_content = tk.Frame(auto_load_frame.inner_frame, bg=self.colors['bg_card'])
        auto_load_content.pack(fill='x', pady=10)
        
        # Чекбокс автозагрузки
        self.auto_load_var = tk.BooleanVar(value=self.auto_load_enabled)
        auto_load_check = tk.Checkbutton(auto_load_content, 
                                       text="Включить автозагрузку изображения при запуске",
                                       variable=self.auto_load_var,
                                       command=self.toggle_auto_load_settings,
                                       bg=self.colors['bg_card'],
                                       fg=self.colors['text_primary'],
                                       selectcolor=self.colors['bg_secondary'],
                                       activebackground=self.colors['bg_card'],
                                       activeforeground=self.colors['text_primary'],
                                       font=('Arial', 10))
        auto_load_check.pack(anchor='w', pady=5)
        
        # Фрейм для выбора файла автозагрузки
        self.auto_load_file_frame = tk.Frame(auto_load_content, bg=self.colors['bg_card'])
        if self.auto_load_enabled:
            self.auto_load_file_frame.pack(fill='x', pady=10)
        
        # Выбор файла для автозагрузки
        file_selection_frame = tk.Frame(self.auto_load_file_frame, bg=self.colors['bg_card'])
        file_selection_frame.pack(fill='x', pady=5)
        
        file_label = tk.Label(file_selection_frame, text="Путь к изображению:", 
                            bg=self.colors['bg_card'], fg=self.colors['text_primary'],
                            font=('Arial', 9))
        file_label.pack(anchor='w', pady=(0, 5))
        
        file_path_frame = tk.Frame(file_selection_frame, bg=self.colors['bg_card'])
        file_path_frame.pack(fill='x', pady=2)
        
        self.auto_load_path_var = tk.StringVar(value=self.auto_load_path)
        self.auto_load_path_entry = tk.Entry(file_path_frame, 
                                           textvariable=self.auto_load_path_var,
                                           bg=self.colors['bg_secondary'],
                                           fg=self.colors['text_primary'],
                                           font=('Arial', 9),
                                           width=50)
        self.auto_load_path_entry.pack(side='left', fill='x', expand=True, padx=(0, 5))
        
        self.browse_auto_load_button = RoundedButton(file_path_frame, "Обзор", 
                                                   self.browse_auto_load_file,
                                                   bg_color='#666666', fg_color='white',
                                                   width=60, height=25, corner_radius=6)
        self.browse_auto_load_button.pack(side='left')
        
        # Настройки автозапуска с Windows
        windows_autostart_frame = ModernCard(settings_container, "Автозапуск с Windows", 
                                           bg=self.colors['bg_card'],
                                           border_color=self.colors['bg_card_border'])
        windows_autostart_frame.pack(fill='x', pady=(0, 15))
        
        windows_content = tk.Frame(windows_autostart_frame.inner_frame, bg=self.colors['bg_card'])
        windows_content.pack(fill='x', pady=10)
        
        self.start_with_windows_var = tk.BooleanVar(value=self.start_with_windows)
        windows_check = tk.Checkbutton(windows_content, 
                                     text="Запускать приложение при старте Windows",
                                     variable=self.start_with_windows_var,
                                     bg=self.colors['bg_card'],
                                     fg=self.colors['text_primary'],
                                     selectcolor=self.colors['bg_secondary'],
                                     activebackground=self.colors['bg_card'],
                                     activeforeground=self.colors['text_primary'],
                                     font=('Arial', 10))
        windows_check.pack(anchor='w', pady=5)
        
        # Запуск в свернутом виде
        self.start_minimized_var = tk.BooleanVar(value=self.start_minimized)
        minimized_check = tk.Checkbutton(windows_content, 
                                       text="Запускать свернутым в трей",
                                       variable=self.start_minimized_var,
                                       bg=self.colors['bg_card'],
                                       fg=self.colors['text_primary'],
                                       selectcolor=self.colors['bg_secondary'],
                                       activebackground=self.colors['bg_card'],
                                       activeforeground=self.colors['text_primary'],
                                       font=('Arial', 10))
        minimized_check.pack(anchor='w', pady=5)
        
        # Кнопка сохранения внизу
        save_frame = tk.Frame(settings_container, bg=self.colors['bg_primary'])
        save_frame.pack(fill='x', pady=(20, 0))
        
        self.save_button = RoundedButton(save_frame, "💾 СОХРАНИТЬ НАСТРОЙКИ", 
                     self.save_settings_and_close,
                     bg_color='#32CD32', fg_color='white',
                     width=220, height=40, corner_radius=8,
                     font=('Arial', 11, 'bold'))
        self.save_button.pack(anchor='center')
        
        # === ЖУРНАЛ СИСТЕМЫ ===
        log_container = tk.Frame(log_frame, bg=self.colors['bg_primary'])
        log_container.pack(fill='both', expand=True, padx=10, pady=10)
        
        # Заголовок журнала
        log_title = tk.Label(log_container, text="Журнал системы", 
                           bg=self.colors['bg_primary'], fg=self.colors['accent'],
                           font=('Arial', 14, 'bold'))
        log_title.pack(anchor='w', pady=(0, 10))
        
        # Создаем консоль для журнала
        self.console_widget_settings = CompactConsole(
            log_container, 
            self.colors['console_bg'], 
            self.colors['console_fg'],
            height=15
        )
        self.console_widget_settings.pack(fill='both', expand=True)
        
        # Кнопка очистки журнала
        clear_log_frame = tk.Frame(log_container, bg=self.colors['bg_primary'])
        clear_log_frame.pack(fill='x', pady=(10, 0))
        
        clear_log_button = RoundedButton(clear_log_frame, "🧹 Очистить журнал", 
                                       self.clear_log,
                                       bg_color='#666666', fg_color='white',
                                       width=150, height=35, corner_radius=8)
        clear_log_button.pack(anchor='center')

    def toggle_auto_load_settings(self):
        """Переключение видимости настроек автозагрузки"""
        self.auto_load_enabled = self.auto_load_var.get()
        if self.auto_load_enabled:
            self.auto_load_file_frame.pack(fill='x', pady=10)
        else:
            self.auto_load_file_frame.pack_forget()

    def browse_auto_load_file(self):
        """Выбор файла для автозагрузки"""
        filetypes = [
            ('Image files', '*.png *.jpg *.jpeg *.bmp *.gif'),
            ('All files', '*.*')
        ]
        
        filename = filedialog.askopenfilename(
            title="Выберите изображение для автозагрузки",
            filetypes=filetypes
        )
        
        if filename:
            self.auto_load_path_var.set(filename)

    def clear_log(self):
        """Очистка журнала"""
        if hasattr(self, 'console_widget_settings'):
            self.console_widget_settings.clear()
            self.log("🧹 Журнал очищен")

    def auto_detect_arduino(self):
        """Автоматическое определение порта Arduino"""
        self.log("🔍 Автопоиск Arduino...")
        
        ports = self.get_available_ports()
        
        if not ports:
            self.auto_status_text = "❌ Arduino не найдена"
            self.auto_status_color = 'error'
            if hasattr(self, 'auto_status'):
                self.auto_status.config(text=self.auto_status_text, fg=self.colors[self.auto_status_color])
            self.log("❌ COM-порты не найдены!")
            return
        
        self.log(f"✅ Найдено портов: {len(ports)}")
        
        # Автоматический поиск по приоритету
        priority_ports = ['COM6', 'COM3', 'COM4', 'COM5', 'COM7', 'COM8']
        
        for port_name in priority_ports:
            for port in ports:
                if port_name in port:
                    self.current_port = port_name
                    self.auto_status_text = f"✅ Найдена Arduino: {port_name}"
                    self.auto_status_color = 'success'
                    if hasattr(self, 'auto_status'):
                        self.auto_status.config(text=self.auto_status_text, fg=self.colors[self.auto_status_color])
                    self.log(f"🔍 Автоопределение: {port_name}")
                    return
        
        # Если не нашли по приоритету, берем первый доступный
        if ports:
            first_port = ports[0].split(' - ')[0]
            self.current_port = first_port
            self.auto_status_text = f"✅ Найдена Arduino: {first_port}"
            self.auto_status_color = 'success'
            if hasattr(self, 'auto_status'):
                self.auto_status.config(text=self.auto_status_text, fg=self.colors[self.auto_status_color])
            self.log(f"🔍 Используется первый доступный порт: {first_port}")
        else:
            self.auto_status_text = "❌ Arduino не найдена"
            self.auto_status_color = 'error'
            if hasattr(self, 'auto_status'):
                self.auto_status.config(text=self.auto_status_text, fg=self.colors[self.auto_status_color])

    def get_available_ports(self):
        ports = []
        try:
            available_ports = list(serial.tools.list_ports.comports())
            for port in available_ports:
                port_info = f"{port.device} - {port.description}"
                ports.append(port_info)
        except Exception as e:
            self.log(f"❌ Ошибка сканирования портов: {e}")
        return ports

    def connect_to_arduino(self):
        # Автоматически определяем порт перед подключением
        if not self.current_port:
            self.auto_detect_arduino()
            
        if not self.current_port:
            self.log("❌ Порт не выбран!")
            messagebox.showerror("Ошибка", "Порт не выбран! Проверьте настройки подключения.")
            return
        
        self.log(f"🔗 Подключение к {self.current_port}...")
        threading.Thread(target=self.direct_connect_to_port, args=(self.current_port,), daemon=True).start()

    def direct_connect_to_port(self, port_name):
        try:
            if ' - ' in port_name:
                port_name = port_name.split(' - ')[0]
            if self.ser:
                self.ser.close()
                self.ser = None
            self.log(f"🔌 Открываю {port_name}...")
            self.ser = serial.Serial(port=port_name, baudrate=115200, timeout=1, write_timeout=1)
            time.sleep(2)
            if self.ser.is_open:
                self.log("✅ Порт открыт, ожидаем Arduino...")
                if self.ser.in_waiting > 0:
                    initial_data = self.ser.read_all()
                    self.log(f"📥 Начальные данные: {initial_data}")
                start_time = time.time()
                while time.time() - start_time < 5:
                    if self.ser.in_waiting > 0:
                        data = self.ser.readline().decode('utf-8', errors='ignore').strip()
                        if data:
                            self.log(f"📨 Получено: {data}")
                            if "ARDUINO_READY" in data:
                                self.config["last_port"] = port_name
                                self.save_config()
                                self.start_reading_thread()
                                self.log("🎉 Успешное подключение к Arduino!")
                                self.root.after(0, self.update_status)
                                return True
                    time.sleep(0.1)
                self.log("⚠️ Подключено, но Arduino не отправила сигнал готовности")
                self.config["last_port"] = port_name
                self.save_config()
                self.start_reading_thread()
                self.root.after(0, self.update_status)
                self.log("📊 Начинаем отправку системной информации...")
                return True
        except Exception as e:
            self.log(f"❌ Ошибка подключения: {str(e)}")
            if self.ser:
                try:
                    self.ser.close()
                except:
                    pass
                self.ser = None
            return False

    def disconnect_arduino(self):
        if self.ser:
            try:
                self.ser.close()
                self.log("🔌 Отключено от Arduino")
            except:
                pass
            self.ser = None
        # Не сбрасываем current_port при отключении, чтобы можно было переподключиться
        self.update_status()

    def start_reading_thread(self):
        if self.read_thread and self.read_thread.is_alive():
            return
        self.read_thread = threading.Thread(target=self.read_arduino_data, daemon=True)
        self.read_thread.start()

    def start_background_monitoring(self):
        if self.monitor_thread and self.monitor_thread.is_alive():
            return
        self.monitor_thread = threading.Thread(target=self._monitoring_worker, daemon=True)
        self.monitor_thread.start()

    def _monitoring_worker(self):
        while self.is_running and not self.stop_threads:
            try:
                system_info = self.system_monitor.get_system_info()
                if self.is_running:
                    self.root.after(0, lambda: self._update_gui(system_info))
                
                # ⚡ ВАЖНО: Не отправляем системную информацию во время отправки изображения
                if (self.ser and self.ser.is_open and 
                    not self.pause_system_monitoring and 
                    not self.image_sender.is_sending_image):
                    self._send_to_arduino(system_info)
                    
                time.sleep(3)
            except Exception as e:
                print(f"Ошибка в monitoring worker: {e}")
                time.sleep(3)

    def _update_gui(self, system_info):
        if not self.is_running:
            return
        try:
            self.cpu_label.config(text=f"💻 CPU: {system_info['cpu']}%")
            self.ram_label.config(text=f"🧠 RAM: {system_info['ram']}%")
            self.gpu_label.config(text=f"🎮 GPU: {system_info['gpu']}%")
            self.temp_label.config(text=f"🌡 TEMP: {system_info['temp']}°C")
        except Exception as e:
            print(f"Ошибка обновления GUI: {e}")

    def _send_to_arduino(self, system_info):
        try:
            # Отправляем все параметры в одной строке для уменьшения задержки
            data_string = f"C:{system_info['cpu']},R:{system_info['ram']},G:{system_info['gpu']},T:{system_info['temp']}\n"
            self.ser.write(data_string.encode('utf-8'))
            self.ser.flush()
            self.log(f"📤 Отправлено: {data_string.strip()}")
        except Exception as e:
            self.log(f"❌ Ошибка отправки: {e}")

    def read_arduino_data(self):
        self.log("👂 Ожидание данных от Arduino...")
        buffer = ""
        while self.is_running and self.ser and self.ser.is_open:
            try:
                # ⚡ ВАЖНО: Не читаем данные во время отправки изображения
                if self.pause_reading:
                    time.sleep(0.1)
                    continue
                    
                if self.ser.in_waiting > 0:
                    data = self.ser.read(self.ser.in_waiting).decode('utf-8', errors='ignore')
                    buffer += data
                    while '\n' in buffer:
                        line, buffer = buffer.split('\n', 1)
                        command = line.strip()
                        if command:
                            self.handle_arduino_command(command)
                time.sleep(0.01)
            except Exception as e:
                self.log(f"❌ Ошибка чтения: {e}")
                break

    def handle_arduino_command(self, command):
        # Обрабатываем команды связанные с изображениями
        if command == "READY_FOR_IMAGE":
            self.log("✅ Arduino готова к приему изображения")
            return
        elif command == "START_DRAWING":
            self.log("🎨 Arduino начала рисование изображения")
            return
        elif command == "IMAGE_COMPLETE":
            self.log("✅ Arduino завершила загрузку изображения")
            return
        elif command.startswith("PROGRESS:"):
            progress = command.split(":")[1]
            self.log(f"🔄 Прогресс Arduino: {progress}%")
            return
        elif command.startswith("ERROR:"):
            error_msg = command.split(":", 1)[1]
            self.log(f"❌ Ошибка Arduino: {error_msg}")
            return
        elif command.startswith("DEBUG:"):
            # Логируем отладочную информацию от Arduino
            self.log(f"🔍 {command}")
            return
            
        # Фильтруем отладочные сообщения от Arduino
        if command in ["System info values updated on display", 
                      "CPU updated to:", "RAM updated to:", 
                      "GPU updated to:", "Temp updated to:",
                      "DEBUG Processing system info:", 
                      "DEBUG Received:"]:
            return
            
        self.log(f"📨 Получено: {command}")
        
        # Обрабатываем остальные команды от Arduino
        if command in ["VOLUME_UP", "VOLUME_DOWN", "PLAY_PAUSE", "PREV_TRACK", "NEXT_TRACK"]:
            self.handle_media_command(command)
        elif command == "ARDUINO_READY":
            self.log("🎉 Arduino готова к работе!")
        elif command == "TEST_COMPLETE":
            self.log("✅ Тест выполнен успешно")
        elif command == "CLEARED":
            self.log("🧹 Экран очищен")
        elif command == "DISPLAY_RESET_DONE":
            self.log("🔄 Дисплей сброшен к системной информации")
        elif command.startswith("MEDIA:"):
            self.log(f"🎮 Медиа команда: {command[6:]}")
        else:
            # Логируем только неизвестные команды, которые не являются техническими
            if not any(tech_msg in command for tech_msg in ["updated", "DEBUG", "System info"]):
                self.log(f"⚠️ Неизвестная команда: {command}")

    def handle_media_command(self, command):
        try:
            result = self.media_controller.handle_command(command)
            if result:
                self.log(f"🎮 {result}")
                return result
            else:
                self.log(f"⚠️ Неизвестная медиа-команда: {command}")
                return None
        except Exception as e:
            self.log(f"❌ Ошибка обработки медиа-команды: {e}")
            return None

    def change_layout(self, layout_name):
        if self.media_controller.set_layout(layout_name):
            for name, button in self.layout_buttons.items():
                if name == layout_name:
                    button.set_color(self.colors['accent'], 'white')
                else:
                    button.set_color('#444444', 'white')
            # Убрано обновление текста описания раскладки
            self.log(f"🎮 Изменена раскладка: {self.media_controller.get_layout_description()}")
            self.save_config()

    def start_auto_connect(self):
        threading.Thread(target=self.auto_connect, daemon=True).start()

    def auto_connect(self):
        if not self.config.get("auto_connect", True):
            return
        self.log("🔍 Автоподключение к Arduino...")
        self.direct_connect_to_port(self.current_port)

    def log(self, message):
        if not self.is_running:
            return
        try:
            # Логируем в консоль настроек если она существует
            if hasattr(self, 'console_widget_settings'):
                self.console_widget_settings.log(message)
        except:
            pass

    def update_status(self):
        if not self.is_running:
            return
        if self.current_port and self.ser and self.ser.is_open:
            self.arduino_status_text = "🟢 Подключено"
            self.arduino_status_color = 'success'
        else:
            self.arduino_status_text = "🔴 Не подключено"
            self.arduino_status_color = 'error'
        
        # Обновляем тексты
        if hasattr(self, 'arduino_status'):
            self.arduino_status.config(text=self.arduino_status_text, fg=self.colors[self.arduino_status_color])
            self.auto_status.config(text=self.auto_status_text, fg=self.colors[self.auto_status_color])

    def save_settings_and_close(self):
        """Сохраняет настройки и закрывает окно"""
        # Сохраняем настройки автозагрузки
        self.auto_load_enabled = self.auto_load_var.get()
        self.auto_load_path = self.auto_load_path_var.get()
        self.auto_load_on_startup = self.auto_load_var.get()  # Автозагрузка при запуске включается вместе с чекбоксом
        self.start_with_windows = self.start_with_windows_var.get()
        self.start_minimized = self.start_minimized_var.get()
        
        # Сохраняем настройки
        self.config["auto_load_enabled"] = self.auto_load_enabled
        self.config["auto_load_path"] = self.auto_load_path
        self.config["auto_load_on_startup"] = self.auto_load_on_startup
        self.config["start_with_windows"] = self.start_with_windows
        self.config["start_minimized"] = self.start_minimized
        
        self.save_config()
        
        # Обновляем автозагрузку
        if self.auto_load_enabled and self.auto_load_path:
            self.image_sender.set_auto_load(True, self.auto_load_path, self.auto_load_on_startup)
            self.log(f"🚀 Автозагрузка настроена: {self.auto_load_path}")
        else:
            self.image_sender.set_auto_load(False)
        
        # Настраиваем автозапуск с Windows
        self.setup_windows_autostart()
        
        self.settings_window.destroy()
        self.log("⚙️ Настройки сохранены")

    def cleanup(self):
        self.is_running = False
        self.stop_threads = True
        if self.read_thread and self.read_thread.is_alive():
            self.read_thread.join(timeout=1.0)
        if self.monitor_thread and self.monitor_thread.is_alive():
            self.monitor_thread.join(timeout=1.0)
        # Останавливаем автозагрузку
        self.image_sender.stop_auto_load()
        if self.ser:
            try:
                self.ser.close()
            except:
                pass
            self.ser = None
        if self.tray_icon:
            try:
                self.tray_icon.stop()
            except:
                pass
        self.save_config()
        try:
            self.root.quit()
        except:
            pass

def main():
    # Проверяем аргументы командной строки для запуска в свернутом виде
    start_minimized = '--minimized' in sys.argv
    
    try:
        import serial
        import psutil
        import serial.tools.list_ports
        import pyautogui
        from PIL import Image, ImageTk
    except ImportError as e:
        print(f"❌ Отсутствуют библиотеки: {e}")
        print("💡 Установите: pip install pyserial psutil pyautogui pillow pystray")
        return
    
    root = tk.Tk()
    app = ArduinoSystemMonitor(root)
    
    # Устанавливаем флаг запуска в свернутом виде
    if start_minimized:
        app.start_minimized = True
    
    def on_closing():
        # Просто сворачиваем в трей без уведомления
        app.minimize_to_tray()
    
    root.protocol("WM_DELETE_WINDOW", on_closing)
    
    try:
        root.mainloop()
    except Exception as e:
        print(f"Ошибка: {e}")
    finally:
        app.cleanup()

if __name__ == "__main__":
    main()
