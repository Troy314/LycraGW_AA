#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# code by Elfrich GONZALEZ AREVALO and code improved by chatGPT (prompts by Sylvain GERANTON) 13/oct/2025
# final version 17/nov/2025
import datetime

from PyQt5 import QtCore, QtWidgets
from PyQt5.QtCore import QThread, pyqtSignal, QTimer


import serial
import serial.tools.list_ports
import sys
import re
from collections import deque
import time
import class_gui0
import gui0
import class_serial_plot as CSP_B_Hole

# ==========================
# CONSTANTES
# ==========================
VOLT_CONV = 5 / 4095      # Conversion ADC 12 bits
BUFFER_MAXLEN = 5000      # Nombre maximal de points stockés
PLOT_INTERVAL_MS = 100#5#100    # Fréquence d'update GUI
COM_REFRESH_MS = 100#500      # Fréquence de rafraîchissement COM
LOG_FLUSH_EVERY = 50

# ==========================
# BUFFER CIRCULAIRE CAPTEUR
# ==========================
class SensorBuffer:
    def __init__(self, maxlen=BUFFER_MAXLEN):
        self.times = deque(maxlen=maxlen)
        self.volts = deque(maxlen=maxlen)

    def append(self, voltage, timestamp):
        self.volts.append(voltage)
        self.times.append(timestamp)

    def get_arrays(self):
        return list(self.times), list(self.volts)

    def clean(self):
        self.times.clear()
        self.volts.clear()

# ==========================
# THREAD DE LECTURE SÉRIE
# ==========================
class SerialReader(QThread):
    new_data = pyqtSignal(float, float)   # voltage, timestamp
    log_signal = pyqtSignal(str)
    finished_signal = pyqtSignal()
    error_signal = pyqtSignal(str)

    def __init__(self, port, baudrate=115200, duration=60, str_experiment="Experiment"  ):
        super().__init__()
        self.port = port
        self.baudrate = baudrate
        self.duration = duration
        self.running = True
        self.ser = None
        self.timestamp = 0
        self.name_experiment = str_experiment


    def run(self):
        try:
            self.ser = serial.Serial(
                port=self.port,
                baudrate=self.baudrate,
                parity=serial.PARITY_NONE,
                stopbits=serial.STOPBITS_ONE,
                bytesize=serial.EIGHTBITS,
                timeout=0.5
            )
            self.ser.reset_input_buffer()
        except Exception as e:
            self.error_signal.emit(f"Erreur ouverture port {self.port}: {e}")
            return

        start_time = time.time()
        log_count = 0
        logfile = f"{self.name_experiment}_{datetime.datetime.now()}.txt"

        with open(logfile, "a", buffering=1) as f:        
            array0 = [[0,0] for _ in range(10)]
            #print(time.time())
            print(self.duration)
            timestamp = 0
            #while self.running and (time.time() - start_time) < self.duration:#-56.5:
            while    timestamp < self.duration:
                try:
                    # Vérifie si le port est encore disponible
                    if self.port not in [p.device for p in serial.tools.list_ports.comports()]:
                        self.error_signal.emit(f"Port {self.port} déconnecté !")
                        break

                    line = self.ser.readline().decode("utf8", errors="ignore").strip()
                    if not line:
                        continue

                    # Lecture des 10 valeurs précédentes
                    for j in range(10):
                        aux100 = self.ser.readline().decode("utf8", errors="ignore").strip()
                        parts100 = aux100.split(',')
                        if len(parts100) >= 2:
                            aux0 = re.sub(r'[^0-9]', '', parts100[0])
                            aux1 = re.sub(r'[^0-9]', '', parts100[1])
                            array0[j] = [aux0, aux1]

                    # Lecture principale
                    parts = line.split(',')
                    if len(parts) >= 2:
                        aux0 = re.sub(r'[^0-9]', '', parts[0])
                        aux1 = re.sub(r'[^0-9]', '', parts[1])
                        if aux0 and aux1 and int(aux0) != 0:
                            timestamp = int(aux1)/500#1000
                            voltage = int(aux0)*VOLT_CONV
                            self.new_data.emit(voltage, timestamp)

                            # Logging
                            f.write(f"Volts[V]: {voltage:.4f} time: {timestamp:.6f}\n")
                            for j in range(10):
                                a0,a1 = array0[j]
                                if a0 and a1:
                                    f.write(f"Volts[V]: {int(a0)*VOLT_CONV:.4f} time: {int(a1)/500:.6f}\n")
                            log_count += 1
                            if log_count >= LOG_FLUSH_EVERY:
                                f.flush()
                                log_count = 0

                except Exception as e_line:
                    self.log_signal.emit(f"Erreur lecture ligne: {e_line}")
                    break

        if self.ser and self.ser.is_open:
            self.ser.close()
        self.finished_signal.emit()

    def stop(self):
        self.running = False
        if self.ser and self.ser.is_open:
            self.ser.close()

# ==========================
# CONTROLEUR PRINCIPAL
# ==========================
class AppController(QtCore.QObject):
    def __init__(self, mon_interface):
        super().__init__()
        self.ui = mon_interface
        self.sensor1 = SensorBuffer()
        self.sensor2 = SensorBuffer()
        self.reader = None
        self.connected_ports = []

        #self.ui.Btn_Con.clicked.connect(self.start_acquisition)

        # Capteurs CSP pour compatibilité
        self.sensor_obj1 = CSP_B_Hole.Sensor_B_Hole("Sensor 1","","",0,0)
        self.sensor_obj2 = CSP_B_Hole.Sensor_B_Hole("Sensor 2","","",0,0)

        # Timer pour refresh GUI
        self.timer = QTimer()
        self.timer.setInterval(PLOT_INTERVAL_MS)
        self.timer.timeout.connect(self.update_plots)


        # Timer pour refresh COM
        self.timer_com = QTimer()
        self.timer_com.setInterval(COM_REFRESH_MS)
        self.timer_com.timeout.connect(self.update_com_ports)
        self.timer_com.start()

        # Boutons
        self.ui.Btn_Con.clicked.connect(self.start_acquisition)
        self.ui.Btn_stop_2.clicked.connect(self.stop_acquisition)

    # ------------------------
    # DETECTION DES PORTS COM
    # ------------------------
    def update_com_ports(self):
        ports = serial.tools.list_ports.comports()
        port_list = []
        for p in ports:
            name = p.device
            desc = p.description[:44] + "..." if len(p.description) > 50 else p.description
            port_list.append(f"{name} - {desc}")

        if port_list != self.connected_ports:
            self.connected_ports = port_list
            current_idx = self.ui.comboBox_port_com.currentIndex()
            self.ui.comboBox_port_com.clear()
            self.ui.comboBox_port_com.addItems(self.connected_ports)
            # Tenter de garder le même port sélectionné
            if current_idx < len(self.connected_ports):
                self.ui.comboBox_port_com.setCurrentIndex(current_idx)

    # ------------------------
    # ACQUISITION
    # ------------------------
    def start_acquisition(self):
        idx = self.ui.comboBox_port_com.currentIndex()

        if idx < 0 or idx >= len(self.connected_ports):
            return
        port_text = self.ui.comboBox_port_com.currentText()
        port_device = port_text.split(" - ")[0].strip()

        self.sensor1.clean()
        self.sensor2.clean()

        self.reader = SerialReader(port_device, duration=int(self.ui.lineEdit_3.text()),str_experiment = self.ui.lineEdit.text())
        self.reader.new_data.connect(self.handle_new_data)
        self.reader.log_signal.connect(self.handle_log)
        self.reader.error_signal.connect(self.handle_error)
        self.reader.finished_signal.connect(self.handle_finished)
        self.reader.start()
        self.timer.start()

    def stop_acquisition(self):
        if self.reader:
            self.reader.stop()
            self.reader.wait()
        self.timer.stop()

    # ------------------------
    # TRAITEMENT DES DONNÉES
    # ------------------------
    def handle_new_data(self, voltage, timestamp):
        #timestamp = int(aux1) / 1000
        self.sensor1.append(voltage, timestamp)
        self.sensor2.append(voltage, timestamp)
        self.sensor_obj1.set_arrayconv(voltage)
        self.sensor_obj1.setV_X(timestamp)
        self.sensor_obj2.set_arrayconv(voltage)
        self.sensor_obj2.setV_X(timestamp)
        self.shift_image(timestamp, 60) #

    # ------------------------
    # AFFICHAGE PLOTS
    # ------------------------
    def update_plots(self):
        t1, v1 = self.sensor1.get_arrays()
        t2, v2 = self.sensor2.get_arrays()
        if len(t1) > 1:
            self.ui.plot_sensor.setData(t1, v1)
        if len(t2) > 1:
            self.ui.plot_sensor_2.setData(t2, v2)



    # ------------------------
    # UTILITAIRES
    # ------------------------
    def shift_image(self, current_time, shift_value):
        shift1 = shift_value
        shift2 = 1 #round(shift1/30)

        if (len(self.sensor_obj1.abscisses) == len(self.sensor_obj1.array_conv_v)) and current_time > shift1:
            if len(self.sensor_obj1.abscisses) > 0:
                self.sensor1.volts.popleft()
                self.sensor1.times.popleft()
        if (len(self.sensor_obj2.abscisses) == len(self.sensor_obj2.array_conv_v)) and current_time > shift2:
            if len(self.sensor_obj2.abscisses) > 0:
                self.sensor2.volts.popleft()
                self.sensor2.times.popleft()

    def handle_log(self, text):
        print(text)

    def handle_error(self, text):
        print("ERROR:", text)
        self.stop_acquisition()

    def handle_finished(self):
        print("Acquisition terminée")
        self.stop_acquisition()

# ==========================
# MAIN
# ==========================
def main():
    app = QtWidgets.QApplication(sys.argv)
    mon_interface = class_gui0.MonInterface()
    controller = AppController(mon_interface)
    mon_interface.show()
    sys.exit(app.exec_())

if __name__ == "__main__":
    main()