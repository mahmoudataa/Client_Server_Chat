import socket
import threading
import os
from datetime import datetime

class ConnectionHandler:
    """فئة معالجة الاتصال مع العميل"""
    def __init__(self, client_socket, client_address):
        self.client_socket = client_socket
        self.client_address = client_address
        self.username = None

    def set_username(self, username):
        self.username = username

    def receive(self):
        """استقبال البيانات من العميل"""
        return self.client_socket.recv(4096).decode('utf-8')

    def send(self, message):
        """إرسال البيانات للعميل"""
        self.client_socket.send(message.encode('utf-8'))

    def send_file_data(self, data):
        """إرسال بيانات الملف"""
        self.client_socket.send(data)

    def close(self):
        """إغلاق الاتصال"""
        self.client_socket.close()

class ChatManager:
    """فئة إدارة المحادثات"""
    def __init__(self):
        self.clients = {}
        self.lock = threading.Lock()

    def add_client(self, client_id, handler):
        """إضافة عميل جديد"""
        with self.lock:
            self.clients[client_id] = handler

    def remove_client(self, client_id):
        """إزالة عميل"""
        with self.lock:
            if client_id in self.clients:
                del self.clients[client_id]

    def broadcast(self, message, sender_id=None):
        """بث رسالة لجميع العملاء"""
        with self.lock:
            for client_id, handler in self.clients.items():
                if client_id != sender_id:
                    try:
                        handler.send(message)
                    except:
                        self.remove_client(client_id)

class FileManager:
    """فئة إدارة الملفات"""
    def __init__(self, upload_dir="uploads"):
        self.upload_dir = upload_dir
        if not os.path.exists(upload_dir):
            os.makedirs(upload_dir)

    def save_file(self, filename, file_data):
        """حفظ الملف المرسل"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_filename = f"{timestamp}_{filename}"
        filepath = os.path.join(self.upload_dir, safe_filename)
        
        with open(filepath, 'wb') as f:
            f.write(file_data)
        
        return safe_filename, os.path.getsize(filepath)

class CommunicationFacade:
    """واجهة مبسطة للاتصال (Facade Pattern)"""
    def __init__(self, chat_manager, file_manager):
        self.chat_manager = chat_manager
        self.file_manager = file_manager

    def handle_client(self, handler):
        """معالجة اتصال العميل"""
        try:
            # استقبال اسم المستخدم
            username = handler.receive()
            handler.set_username(username)
            client_id = f"{handler.client_address[0]}:{handler.client_address[1]}"
            
            self.chat_manager.add_client(client_id, handler)
            
            # إعلام الجميع بوصول مستخدم جديد
            welcome_msg = f"[SERVER] {username} joined the chat!"
            self.chat_manager.broadcast(welcome_msg, client_id)
            handler.send(f"[SERVER] Welcome {username}!")
            
            while True:
                # استقبال نوع الرسالة
                msg_type = handler.receive()
                
                if msg_type == "CHAT":
                    # رسالة نصية
                    message = handler.receive()
                    formatted_msg = f"[{username}] {message}"
                    self.chat_manager.broadcast(formatted_msg, client_id)
                    
                elif msg_type == "FILE":
                    # ملف
                    filename = handler.receive()
                    file_size = int(handler.receive())
                    
                    # استقبال بيانات الملف
                    file_data = b""
                    remaining = file_size
                    while remaining > 0:
                        chunk = handler.client_socket.recv(min(4096, remaining))
                        if not chunk:
                            break
                        file_data += chunk
                        remaining -= len(chunk)
                    
                    # حفظ الملف
                    saved_name, saved_size = self.file_manager.save_file(filename, file_data)
                    
                    # إعلام الجميع
                    file_msg = f"[{username}] shared file: {filename} (saved as: {saved_name})"
                    self.chat_manager.broadcast(file_msg, client_id)
                    handler.send(f"[SERVER] File {filename} uploaded successfully!")
                    
                elif msg_type == "EXIT":
                    break
                    
        except Exception as e:
            print(f"Error with client {handler.client_address}: {e}")
        finally:
            if handler.username:
                leave_msg = f"[SERVER] {handler.username} left the chat!"
                self.chat_manager.broadcast(leave_msg)
            handler.close()
            self.chat_manager.remove_client(client_id)

class ChatServer:
    """السيرفر الرئيسي (مطبق مبدأ SRP من SOLID)"""
    def __init__(self, host='127.0.0.1', port=5555):
        self.host = host
        self.port = port
        self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        
        self.chat_manager = ChatManager()
        self.file_manager = FileManager()
        self.comm_facade = CommunicationFacade(self.chat_manager, self.file_manager)

    def start(self):
        """تشغيل السيرفر"""
        try:
            self.server_socket.bind((self.host, self.port))
            self.server_socket.listen(5)
            print(f"[*] Server started on {self.host}:{self.port}")
            print(f"[*] Upload directory: {self.file_manager.upload_dir}")
            
            while True:
                client_socket, client_address = self.server_socket.accept()
                print(f"[+] New connection from {client_address}")
                
                handler = ConnectionHandler(client_socket, client_address)
                
                # تشغيل thread جديد لكل عميل
                client_thread = threading.Thread(
                    target=self.comm_facade.handle_client,
                    args=(handler,)
                )
                client_thread.daemon = True
                client_thread.start()
                
        except KeyboardInterrupt:
            print("\n[!] Server shutting down...")
        except Exception as e:
            print(f"[!] Server error: {e}")
        finally:
            self.server_socket.close()

if __name__ == "__main__":
    server = ChatServer()
    server.start()