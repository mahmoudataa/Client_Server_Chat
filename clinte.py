import socket
import threading
import tkinter as tk
from tkinter import scrolledtext, filedialog, messagebox
import os
from datetime import datetime

class NetworkClient:
    """فئة إدارة اتصال الشبكة"""
    def __init__(self):
        self.client_socket = None
        self.connected = False

    def connect(self, host, port, username):
        """الاتصال بالسيرفر"""
        try:
            self.client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.client_socket.connect((host, port))
            self.client_socket.send(username.encode('utf-8'))
            self.connected = True
            return True
        except Exception as e:
            print(f"Connection error: {e}")
            return False

    def send_message(self, message_type, data=None):
        """إرسال رسالة للسيرفر"""
        if not self.connected:
            return False
            
        try:
            self.client_socket.send(message_type.encode('utf-8'))
            
            if message_type == "CHAT" and data:
                self.client_socket.send(data.encode('utf-8'))
            elif message_type == "FILE" and data:
                filename, file_data = data
                self.client_socket.send(filename.encode('utf-8'))
                self.client_socket.send(str(len(file_data)).encode('utf-8'))
                self.client_socket.send(file_data)
            elif message_type == "EXIT":
                pass
                
            return True
        except Exception as e:
            print(f"Send error: {e}")
            return False

    def receive(self):
        """استقبال الرسائل من السيرفر"""
        while self.connected:
            try:
                message = self.client_socket.recv(4096).decode('utf-8')
                yield message
            except:
                break

    def disconnect(self):
        """قطع الاتصال"""
        if self.connected:
            self.send_message("EXIT")
            self.client_socket.close()
            self.connected = False

class ChatGUI:
    """واجهة المستخدم الرسومية"""
    def __init__(self):
        self.network_client = NetworkClient()
        self.username = None
        
        # إنشاء النافذة الرئيسية
        self.window = tk.Tk()
        self.window.title("Chat & File Sharing")
        self.window.geometry("600x500")
        
        self.setup_ui()

    def setup_ui(self):
        """إعداد واجهة المستخدم"""
        # إطار الاتصال
        connection_frame = tk.Frame(self.window)
        connection_frame.pack(pady=10)
        
        tk.Label(connection_frame, text="Username:").pack(side=tk.LEFT, padx=5)
        self.username_entry = tk.Entry(connection_frame, width=15)
        self.username_entry.pack(side=tk.LEFT, padx=5)
        
        tk.Label(connection_frame, text="Server:").pack(side=tk.LEFT, padx=5)
        self.server_entry = tk.Entry(connection_frame, width=15)
        self.server_entry.insert(0, "127.0.0.1")
        self.server_entry.pack(side=tk.LEFT, padx=5)
        
        tk.Label(connection_frame, text="Port:").pack(side=tk.LEFT, padx=5)
        self.port_entry = tk.Entry(connection_frame, width=10)
        self.port_entry.insert(0, "5555")
        self.port_entry.pack(side=tk.LEFT, padx=5)
        
        self.connect_button = tk.Button(
            connection_frame, 
            text="Connect", 
            command=self.connect_to_server,
            bg="green", fg="white"
        )
        self.connect_button.pack(side=tk.LEFT, padx=10)
        
        # منطقة المحادثة
        self.chat_display = scrolledtext.ScrolledText(
            self.window, 
            height=20,
            state='disabled'
        )
        self.chat_display.pack(padx=10, pady=10, fill=tk.BOTH, expand=True)
        
        # إطار الإدخال
        input_frame = tk.Frame(self.window)
        input_frame.pack(padx=10, pady=10, fill=tk.X)
        
        self.message_entry = tk.Entry(input_frame, width=40)
        self.message_entry.pack(side=tk.LEFT, padx=5, fill=tk.X, expand=True)
        self.message_entry.bind("<Return>", lambda e: self.send_chat_message())
        
        tk.Button(
            input_frame, 
            text="Send", 
            command=self.send_chat_message,
            bg="blue", fg="white"
        ).pack(side=tk.LEFT, padx=5)
        
        tk.Button(
            input_frame, 
            text="Send File", 
            command=self.send_file,
            bg="orange", fg="white"
        ).pack(side=tk.LEFT, padx=5)
        
        tk.Button(
            input_frame, 
            text="Disconnect", 
            command=self.disconnect,
            bg="red", fg="white"
        ).pack(side=tk.LEFT, padx=5)

    def connect_to_server(self):
        """الاتصال بالسيرفر"""
        self.username = self.username_entry.get()
        server = self.server_entry.get()
        port = int(self.port_entry.get())
        
        if not self.username:
            messagebox.showerror("Error", "Please enter a username!")
            return
            
        if self.network_client.connect(server, port, self.username):
            self.connect_button.config(text="Connected", bg="gray", state=tk.DISABLED)
            self.display_message("[SYSTEM]", "Connected to server!")
            
            # تشغيل thread لاستقبال الرسائل
            receive_thread = threading.Thread(target=self.receive_messages)
            receive_thread.daemon = True
            receive_thread.start()
        else:
            messagebox.showerror("Error", "Cannot connect to server!")

    def send_chat_message(self):
        """إرسال رسالة نصية"""
        message = self.message_entry.get()
        if message and self.network_client.connected:
            self.network_client.send_message("CHAT", message)
            self.display_message("[YOU]", message)
            self.message_entry.delete(0, tk.END)

    def send_file(self):
        """إرسال ملف"""
        if not self.network_client.connected:
            messagebox.showerror("Error", "Not connected to server!")
            return
            
        filepath = filedialog.askopenfilename(
            title="Select file to send",
            filetypes=[("All files", "*.*")]
        )
        
        if filepath:
            try:
                filename = os.path.basename(filepath)
                with open(filepath, 'rb') as f:
                    file_data = f.read()
                
                # تحقق من حجم الملف (10MB كحد أقصى)
                if len(file_data) > 10 * 1024 * 1024:
                    messagebox.showerror("Error", "File size exceeds 10MB limit!")
                    return
                
                self.network_client.send_message("FILE", (filename, file_data))
                self.display_message("[SYSTEM]", f"File '{filename}' is being sent...")
                
            except Exception as e:
                messagebox.showerror("Error", f"Cannot send file: {e}")

    def receive_messages(self):
        """استقبال الرسائل من السيرفر"""
        for message in self.network_client.receive():
            self.display_message("", message)

    def display_message(self, sender, message):
        """عرض الرسالة في منطقة المحادثة"""
        self.chat_display.config(state='normal')
        
        if sender:
            timestamp = datetime.now().strftime("%H:%M:%S")
            self.chat_display.insert(tk.END, f"{timestamp} {sender} {message}\n")
        else:
            self.chat_display.insert(tk.END, f"{message}\n")
        
        self.chat_display.config(state='disabled')
        self.chat_display.see(tk.END)

    def disconnect(self):
        """قطع الاتصال"""
        if self.network_client.connected:
            self.network_client.disconnect()
            self.connect_button.config(text="Connect", bg="green", state=tk.NORMAL)
            self.display_message("[SYSTEM]", "Disconnected from server")

    def run(self):
        """تشغيل التطبيق"""
        self.window.mainloop()

if __name__ == "__main__":
    app = ChatGUI()
    app.run()