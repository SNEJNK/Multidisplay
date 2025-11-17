#include "SPI.h"
#include <Adafruit_GFX.h>
#include <ILI9488.h>

#define TFT_CS   10
#define TFT_DC   9
#define TFT_RST  8

// Джойстик
const int joyX = A1;
const int joyY = A2;
const int btn = A3;

ILI9488 tft = ILI9488(TFT_CS, TFT_DC, TFT_RST);

// Переменные для состояний
bool displayOn = true;
bool imageMode = false;
bool receivingImage = false;
bool imageReceivingRequested = false;

// Системная информация
String cpuUsage = "";
String ramUsage = ""; 
String gpuUsage = "";
String gpuTemp = "";

// Переменные для джойстика
unsigned long lastCommandTime = 0;
const unsigned long COMMAND_COOLDOWN = 167;

// Координаты для отображения системной информации
const int startX = 140;
const int cpuY = 110;
const int ramY = 160;
const int gpuY = 210;
const int tempY = 260;

// Переменные для оптимизации отрисовки
String lastCpuUsage = "";
String lastRamUsage = "";
String lastGpuUsage = "";
String lastGpuTemp = "";

// Буфер для серийных данных
String serialBuffer = "";
bool needUpdateDisplay = false;

// Переменные для приема изображения
uint16_t imageWidth = 0;
uint16_t imageHeight = 0;
uint32_t totalPixels = 0;
uint32_t pixelsDrawn = 0;
int currentImageX = 0;
int currentImageY = 0;
unsigned long lastImageProgress = 0;
const unsigned long IMAGE_PROGRESS_INTERVAL = 100;

// Переменные для измерения времени
unsigned long lastLoopTime = 0;
const unsigned long LOOP_INTERVAL = 2;

// Флаг для приоритета изображения
bool imagePriorityMode = false;

// Флаг для принудительной перерисовки всех значений
bool forceRedraw = false;

void setup() {
  pinMode(btn, INPUT_PULLUP);
  
  Serial.begin(115200);
  delay(1000);
  
  tft.begin();
  tft.setRotation(3);
  tft.fillScreen(ILI9488_BLACK);
  
  drawSystemInfoInterface();
  Serial.println("ARDUINO_READY");
}

void loop() {
  unsigned long currentTime = millis();
  
  if (currentTime - lastLoopTime < LOOP_INTERVAL) {
    return;
  }
  lastLoopTime = currentTime;
  
  // ⚡ ВАЖНО: Если идет прием изображения - ТОЛЬКО изображение!
  if (receivingImage || imageReceivingRequested) {
    processImageReceiving();
    return; // ⛔ ПРЕКРАЩАЕМ всю другую обработку!
  }
  
  // 1. Проверяем джойстик
  readJoystick(currentTime);
  
  // 2. Читаем серийные данные
  readSerialData();
  
  // 3. Обновляем дисплей если нужно
  if ((needUpdateDisplay || forceRedraw) && !imageMode && displayOn) {
    updateSystemInfoValues();
    needUpdateDisplay = false;
    forceRedraw = false;
  }
}

// Чтение серийных данных с ограничением
void readSerialData() {
  // Читаем только 2 байта за цикл чтобы гарантировать время выполнения
  byte bytesRead = 0;
  while (Serial.available() && bytesRead < 2) {
    char c = Serial.read();
    bytesRead++;
    
    if (c == '\n') {
      serialBuffer.trim();
      if (serialBuffer.length() > 0) {
        processCommand(serialBuffer);
      }
      serialBuffer = "";
    } else {
      serialBuffer += c;
      if (serialBuffer.length() > 100) {
        serialBuffer = "";
      }
    }
  }
}

// Обработка команд
void processCommand(String command) {
  if (command == "SEND_IMAGE") {
    startImageReceiving();
    return;
  }
  else if (command == "TEST") {
    tft.fillScreen(ILI9488_BLACK);
    tft.setCursor(100, 150);
    tft.print("TEST OK");
    Serial.println("TEST_COMPLETE");
    return;
  }
  else if (command == "CLEAR") {
    tft.fillScreen(ILI9488_BLACK);
    imageMode = false;
    receivingImage = false;
    imageReceivingRequested = false;
    Serial.println("CLEARED");
    return;
  }
  else if (command == "DISPLAY_RESET") {
    resetToSystemInfo();
    return;
  }
  else if (command == "VOLUME_UP" || command == "VOLUME_DOWN" || 
           command == "PREV_TRACK" || command == "NEXT_TRACK" ||
           command == "PLAY_PAUSE") {
    Serial.print("MEDIA:");
    Serial.println(command);
    return;
  }
  
  // Обрабатываем данные системной информации
  bool updated = false;
  int startPos = 0;
  
  while (startPos < command.length()) {
    int commaPos = command.indexOf(',', startPos);
    String singleCommand;
    
    if (commaPos == -1) {
      singleCommand = command.substring(startPos);
    } else {
      singleCommand = command.substring(startPos, commaPos);
    }
    
    singleCommand.trim();
    
    if (singleCommand.length() > 2) {
      char cmdType = singleCommand[0];
      if (cmdType == 'C' && singleCommand[1] == ':') {
        String newCpu = singleCommand.substring(2);
        if (newCpu != cpuUsage) {
          cpuUsage = newCpu;
          updated = true;
        }
      }
      else if (cmdType == 'R' && singleCommand[1] == ':') {
        String newRam = singleCommand.substring(2);
        if (newRam != ramUsage) {
          ramUsage = newRam;
          updated = true;
        }
      }
      else if (cmdType == 'G' && singleCommand[1] == ':') {
        String newGpu = singleCommand.substring(2);
        if (newGpu != gpuUsage) {
          gpuUsage = newGpu;
          updated = true;
        }
      }
      else if (cmdType == 'T' && singleCommand[1] == ':') {
        String newTemp = singleCommand.substring(2);
        if (newTemp != gpuTemp) {
          gpuTemp = newTemp;
          updated = true;
        }
      }
    }
    
    if (commaPos == -1) break;
    startPos = commaPos + 1;
  }
  
  if (updated) {
    needUpdateDisplay = true;
  }
}

// Начало приема изображения
void startImageReceiving() {
  imageReceivingRequested = true;
  receivingImage = true;
  imageWidth = 0;
  imageHeight = 0;
  totalPixels = 0;
  pixelsDrawn = 0;
  currentImageX = 0;
  currentImageY = 0;
  
  // ⚡ ВАЖНО: Очищаем буфер серийного порта перед началом
  while (Serial.available()) {
    Serial.read();
  }
  
  // Очищаем экран и сообщаем о готовности
  tft.fillScreen(ILI9488_BLACK);
  Serial.println("READY_FOR_IMAGE");
}

// Прием изображения - ТОЛЬКО ЭТА ФУНКЦИЯ ВЫПОЛНЯЕТСЯ В РЕЖИМЕ ПРИЕМА
void processImageReceiving() {
  if (imageReceivingRequested) {
    // Ждем размеры изображения (4 байта)
    if (Serial.available() >= 4) {
      imageWidth = Serial.read() | (Serial.read() << 8);
      imageHeight = Serial.read() | (Serial.read() << 8);
      totalPixels = (uint32_t)imageWidth * imageHeight;
      imageReceivingRequested = false;
      
      // Проверяем валидность размеров
      if (imageWidth == 0 || imageHeight == 0 || imageWidth > 480 || imageHeight > 320) {
        Serial.println("ERROR: Invalid image dimensions");
        receivingImage = false;
        imageMode = false;
        drawSystemInfoInterface(); // Возвращаемся к системной информации
        return;
      }
      
      Serial.println("START_DRAWING");
      
      // Показываем сообщение о приеме
      tft.setTextSize(2);
      tft.setTextColor(ILI9488_WHITE);
      tft.setCursor(50, 100);
      tft.print("Receiving image...");
    }
    return;
  }
  
  // Принимаем пиксели - читаем ВСЕ доступные данные
  while (Serial.available() >= 2 && currentImageY < imageHeight) {
    uint16_t color = Serial.read() | (Serial.read() << 8);
    tft.drawPixel(currentImageX, currentImageY, color);
    pixelsDrawn++;
    
    currentImageX++;
    if (currentImageX >= imageWidth) {
      currentImageX = 0;
      currentImageY++;
    }
    
    // Отправляем прогресс каждые 5%
    unsigned long currentTime = millis();
    if (currentTime - lastImageProgress >= IMAGE_PROGRESS_INTERVAL) {
      int progress = (pixelsDrawn * 100) / totalPixels;
      if (progress % 5 == 0) {
        Serial.print("PROGRESS:");
        Serial.println(progress);
      }
      lastImageProgress = currentTime;
    }
    
    // Завершение
    if (currentImageY >= imageHeight) {
      Serial.println("IMAGE_COMPLETE");
      imageMode = true;
      receivingImage = false;
      break; // Выходим из цикла
    }
  }
}

// Основная функция управления джойстиком
void readJoystick(unsigned long currentTime) {
  int x = analogRead(joyX);
  int y = analogRead(joyY);
  int buttonState = digitalRead(btn);
  
  int currentZone = 0;
  if (y < 200) currentZone = 1;
  else if (y > 800) currentZone = 2;
  else if (x < 200) currentZone = 3;
  else if (x > 800) currentZone = 4;
  
  if (currentZone != 0 && currentTime - lastCommandTime >= COMMAND_COOLDOWN) {
    sendJoystickCommand(currentZone, currentTime);
  }
  
  static bool lastButtonState = HIGH;
  static unsigned long buttonPressTime = 0;
  
  if (buttonState == LOW && lastButtonState == HIGH) {
    buttonPressTime = currentTime;
    lastButtonState = LOW;
  }
  else if (buttonState == HIGH && lastButtonState == LOW) {
    if (currentTime - buttonPressTime < 1000 && currentTime - lastCommandTime >= COMMAND_COOLDOWN) {
      Serial.println("PLAY_PAUSE");
      lastCommandTime = currentTime;
    }
    lastButtonState = HIGH;
  }
  else if (buttonState == LOW && currentTime - buttonPressTime > 1000) {
    if (currentTime - lastCommandTime >= COMMAND_COOLDOWN) {
      toggleDisplay();
      lastCommandTime = currentTime;
      buttonPressTime = currentTime + 1000;
    }
  }
}

void sendJoystickCommand(int zone, unsigned long currentTime) {
  switch (zone) {
    case 1: Serial.println("VOLUME_UP"); break;
    case 2: Serial.println("VOLUME_DOWN"); break;
    case 3: Serial.println("PREV_TRACK"); break;
    case 4: Serial.println("NEXT_TRACK"); break;
  }
  lastCommandTime = currentTime;
}

void drawSystemInfoInterface() {
  if (!displayOn) return;
  
  tft.fillScreen(ILI9488_BLACK);
  
  tft.setTextColor(ILI9488_CYAN);
  tft.setTextSize(3);
  tft.setCursor(80, 15);
  tft.println("SYSTEM");
  
  tft.setCursor(100, 45);
  tft.println("INFO");
  
  tft.drawFastHLine(10, 80, 460, ILI9488_WHITE);
  
  tft.setTextSize(3);
  
  tft.setTextColor(ILI9488_RED);
  tft.setCursor(50, cpuY);
  tft.print("CPU:");
  
  tft.setTextColor(ILI9488_GREEN);
  tft.setCursor(50, ramY);
  tft.print("RAM:");
  
  tft.setTextColor(ILI9488_BLUE);
  tft.setCursor(50, gpuY);
  tft.print("GPU:");
  
  tft.setTextColor(ILI9488_YELLOW);
  tft.setCursor(50, tempY);
  tft.print("TEMP:");
  
  // ⚡ ВАЖНО: Принудительно сбрасываем последние значения
  // чтобы все параметры отрисовались сразу
  lastCpuUsage = "";
  lastRamUsage = "";
  lastGpuUsage = "";
  lastGpuTemp = "";
  
  // ⚡ ВАЖНО: Устанавливаем флаг принудительной перерисовки
  forceRedraw = true;
  
  updateSystemInfoValues();
}

void updateSystemInfoValues() {
  if (!displayOn || imageMode) return;
  
  tft.setTextSize(3);
  
  const int areaWidth = 120;
  const int areaHeight = 35;
  
  // ⚡ ВАЖНО: Если forceRedraw = true, отрисовываем ВСЕ значения
  // независимо от того, изменились они или нет
  if (forceRedraw || cpuUsage != lastCpuUsage) {
    String displayText = cpuUsage + "%";
    tft.fillRect(startX, cpuY - 8, areaWidth, areaHeight, ILI9488_BLACK);
    tft.setTextColor(ILI9488_RED);
    tft.setCursor(startX, cpuY);
    tft.print(displayText);
    lastCpuUsage = cpuUsage;
  }
  
  if (forceRedraw || ramUsage != lastRamUsage) {
    String displayText = ramUsage + "%";
    tft.fillRect(startX, ramY - 8, areaWidth, areaHeight, ILI9488_BLACK);
    tft.setTextColor(ILI9488_GREEN);
    tft.setCursor(startX, ramY);
    tft.print(displayText);
    lastRamUsage = ramUsage;
  }
  
  if (forceRedraw || gpuUsage != lastGpuUsage) {
    String displayText = gpuUsage + "%";
    tft.fillRect(startX, gpuY - 8, areaWidth, areaHeight, ILI9488_BLACK);
    tft.setTextColor(ILI9488_BLUE);
    tft.setCursor(startX, gpuY);
    tft.print(displayText);
    lastGpuUsage = gpuUsage;
  }
  
  if (forceRedraw || gpuTemp != lastGpuTemp) {
    String displayText = gpuTemp + "C";
    tft.fillRect(startX, tempY - 8, areaWidth, areaHeight, ILI9488_BLACK);
    tft.setTextColor(ILI9488_YELLOW);
    tft.setCursor(startX, tempY);
    tft.print(displayText);
    lastGpuTemp = gpuTemp;
  }
}

void resetToSystemInfo() {
  imageMode = false;
  receivingImage = false;
  imageReceivingRequested = false;
  drawSystemInfoInterface();
  Serial.println("DISPLAY_RESET_DONE");
}

void toggleDisplay() {
  displayOn = !displayOn;
  if (displayOn) {
    tft.writecommand(ILI9488_SLPOUT);
    delay(120);
    tft.writecommand(ILI9488_DISPON);
    if (imageMode) {
      tft.writecommand(ILI9488_DISPON);
    } else {
      // ⚡ ВАЖНО: При включении дисплея перерисовываем интерфейс
      drawSystemInfoInterface();
    }
  } else {
    tft.writecommand(ILI9488_DISPOFF);
    tft.writecommand(ILI9488_SLPIN);
  }
}
