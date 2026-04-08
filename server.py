from sys import exit, argv # allows access to command-line arguments
from socket import socket, AF_INET, SOCK_STREAM
from socket import timeout as SocketTimeout
import os

MAGIC_NUM = 0xFB23
FILE_REQUEST = 0x01
FILE_RESPONSE = 0x02
BYTES_REQUEST = 4
BUFFER = 4096
GOOD_PACKET = 0X01
BAD_PACKET = 0X00

def response_packet(status, data_length):
    total_length = 8
    packet = bytearray(total_length)
    
    packet[0:2] = [(MAGIC_NUM >> 8), (MAGIC_NUM & 0x00FF)]
    packet[2] = FILE_RESPONSE
    packet[3] = status
    packet[4] = (data_length >> 24) & 0xFF
    packet[5] = (data_length >> 16) & 0xFF
    packet[6] = (data_length >> 8) & 0xFF
    packet[7] = data_length & 0xFF
    
    return packet

def parse_request_packet(packet):
    magic_num = (packet[0] << 8) | packet[1]
    packet_type = packet[2]
    filename_length = packet[3]
    
    if magic_num != MAGIC_NUM:
        print("ERROR: Received packet magic number is invalid, dropping request")
        return None
    
    if packet_type != FILE_REQUEST:
        print("ERROR: Received packet is not a file request, dropping request")
        return None
    
    if filename_length == 0:
        print("ERROR: Received packet has an empty filename, dropping request")
        return None
    
    return filename_length 

def receive_bytes(cnn, size):
    data = bytearray()
    while len(data) < size:
        try:
            chunk = cnn.recv(size - len(data))
            if not chunk:
                return None
            data.extend(chunk)
        except SocketTimeout:
            print("ERROR: Receiving timed out, dropping request")
            return None
        except OSError:
            print("ERROR: Failed to receive data, dropping request")
            return None
    return data

def validate_server_init(argv):
    if len(argv) != 2:
        print("ERROR: One command line argument required: port")
        exit()
        
    _, port = argv
        
    try:
        port = int(port)
    except ValueError:
        print(f"ERROR: The value '{port}' is not an integer")
        exit()
    
    if port < 1024 or port > 32767:
        print(f"ERROR: The value '{port}' is not an integer between 1024 and 32767")
        exit()
    
    return port
    
def create_socket(port):
    try:
        print("Server creating socket")
        sock = socket(AF_INET, SOCK_STREAM)
    except OSError:
        print("ERROR: Failed to create socket")
        exit()
        
    try:
        print(f"Server binding to port {port}")
        sock.bind(("localhost", port))
    except OSError:
        print("ERROR: Failed to bind socket")
        sock.close()
        exit()
        
    try:
        print("Server listening")
        sock.listen()
    except OSError:
        print("ERROR: Failed to listen for connections")
        sock.close()
        exit()
        
    return sock

def connect_socket(sock):
    try:
        conn, client_address = sock.accept()
        conn.settimeout(1)
    except OSError:
        print("ERROR: Failed to accept connection, dropping request")
        return None
    print(f"Accepted connection from {client_address[0]}")
    return conn

def decode_filename(filename_bytes):
    try:
        filename = filename_bytes.decode('utf-8')
    except UnicodeDecodeError:
        print("ERROR: Received filename cannot be decoded, dropping request")
        return None
    return filename

def handle_file_transfer(conn, filename):
    total_sent = 0
    try:
        file_size = os.path.getsize(filename)
        with open(filename, 'rb') as f:
            print("File successfully read")
            try:
                response_header = response_packet(GOOD_PACKET, file_size)
                conn.send(response_header)

                while True:
                    chunk = f.read(BUFFER)
                    if not chunk:
                        break
                    sent = conn.send(chunk)
                    if sent == 0:
                        break
                    total_sent += sent

                print(f"Response sent ({total_sent} bytes)")

            except (OSError, RuntimeError):
                print("ERROR: Failed to send data, dropping request")
    except (FileNotFoundError, PermissionError):
        print("File not available")
        try:
            response_header = response_packet(BAD_PACKET, 0)
            conn.send(response_header)
            print(f"Response sent ({total_sent} bytes)")
        except OSError:
            print("ERROR: Failed to send data, dropping request")

def main():
    sock = None
    try:
        port = validate_server_init(argv)
        sock = create_socket(port)
        
        while True:
            print("Waiting for connections...")
            
            conn = connect_socket(sock)
            if conn is None:
                continue

            try:
                header = receive_bytes(conn, BYTES_REQUEST)
                if header is None:
                    continue
                filename_length = parse_request_packet(header)
                if filename_length is None:
                    continue
                filename_bytes = receive_bytes(conn, filename_length)
                if filename_bytes is None:
                    continue
                filename = decode_filename(filename_bytes)
                if filename is None:
                    continue
                print(f"Received file request for '{filename}'")
                handle_file_transfer(conn, filename)
            finally:
                if conn:
                    conn.close()
                
    finally:
        if sock:
            sock.close()

main()