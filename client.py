from sys import exit, argv 
from socket import socket, AF_INET, SOCK_STREAM, getaddrinfo
from socket import timeout as SocketTimeout
import os #Still passes?

MAGIC_NUM = 0xFB23
FILE_REQUEST = 0x01
FILE_RESPONSE = 0x02
BYTES_RESPONSE = 8
BUFFER = 4096

def request_packet(filename):
    filename_bytes = filename.encode("utf-8")
    file_size = len(filename_bytes)
    
    total_length = 4 + file_size
    packet = bytearray(total_length)
    
    packet[0:2] = [(MAGIC_NUM >> 8), (MAGIC_NUM & 0x00FF)]
    packet[2] = FILE_REQUEST
    packet[3] = file_size
    packet[4:] = filename_bytes
    
    return packet

def client_init(argv):
    if len(argv) != 5:
        print("ERROR: Four command line arguments required: host, port, req-file, and dest-file")
        exit()
    _, host, port, req_file, dest_file = argv
    try:
        port = int(port)
    except ValueError:
        print(f"ERROR: The value '{port}' is not an integer")
        exit()
    if port < 1024 or port > 32767:
        print(f"ERROR: The value '{port}' is not an integer between 1024 and 32767")
        exit()
    return host, port, req_file, dest_file

def convert_ip_address(host, port):
    try:
        services = getaddrinfo(host, port, AF_INET, SOCK_STREAM)
        family, type, proto, canonname, address = services[0]
        return address
    except Exception:
        print("ERROR: Hostname cannot be resolved")
        exit()

def validate_requested_file(file):
    file_length = len(file.encode("utf-8"))
    if file_length < 1:
        print("ERROR: The requested filename is too short")
        exit()
    if file_length > 0xFF:
        print(f"ERROR: The requested filename is too long ({file_length} bytes)")
        exit()

def validate_destination_file(file):
    file_length = len(file.encode("utf-8"))
    if file_length < 1:
        print("ERROR: The destination filename is too short")
        exit()
    if file_length > 0xFF:
        print(f"ERROR: The destination filename is too long ({file_length} bytes)")
        exit()

def check_file_exists(file):
    if os.path.exists(file):
        print(f"ERROR: The destination file '{file}' already exists")
        exit()

def create_socket():
    print("Creating socket")
    try:
        sock = socket(AF_INET, SOCK_STREAM)
        sock.settimeout(1)
        return sock
    except Exception:
        print("ERROR: Failed to create socket")
        exit()

def connect_to_server(address, sckt, req_file):
    print(f"Connecting to {address[0]}:{address[1]}")
    try:
        sckt.connect(address)
    except Exception:
        print("ERROR: Failed to connect to server")
        exit()
    print(f"Connected, requesting file '{req_file}'")

def send_file_request(file_request, sckt):
    try:
        sckt.send(file_request)
    except Exception:
        print("ERROR: Failed to send data")
        exit()

def receive_header(sckt):
    data = bytearray()
    while len(data) < BYTES_RESPONSE:
        try:
            chunk = sckt.recv(BYTES_RESPONSE - len(data))
            if not chunk:
                exit()
            data.extend(chunk)
        except SocketTimeout:
            print("ERROR: Receiving timed out")
            exit()
        except OSError:
            print("ERROR: Failed to receive data")
            exit()
    return data

def parse_response_packet(packet):
    magic_num = (packet[0] << 8) | packet[1]
    packet_type = packet[2]
    status = packet[3]
    data_length = (packet[4] << 24) | (packet[5] << 16) | (packet[6] << 8) | packet[7]

    if magic_num != MAGIC_NUM:
        print("ERROR: Received packet magic number is invalid")
        exit()
    if packet_type != FILE_RESPONSE:
        print("ERROR: Received packet is not a file response")
        exit()
    if status not in (0, 1):
        print("ERROR: Received packet has an invalid status code")
        exit()
    if status == 0:
        print("ERROR: The server was unable to locate requested file")
        exit()

    return magic_num, packet_type, status, data_length

def download_data(sckt, filename, filesize):
    
    print(f"Saving received file as '{filename}'")

    try:
        f = open(filename, 'wb')
    except Exception:
        print("ERROR: Failed to write to file")
        exit()

    bytes_received = 0
    try:
        while bytes_received < filesize:
            try:
                chunk = sckt.recv(BUFFER)
                if not chunk:
                    break
                bytes_received += len(chunk)
                print(f"Received {bytes_received}/{filesize} bytes...")

                try:
                    f.write(chunk)
                except OSError:
                    print("ERROR: Failed to write to file")
                    os.remove(filename)
                    exit()

            except SocketTimeout:
                print("ERROR: Receiving timed out")
                os.remove(filename)
                exit()
            except OSError:
                print("ERROR: Failed to receive data")
                os.remove(filename)
                exit()
    finally:
        f.close()

    if bytes_received != filesize:
        print("ERROR: Received an unexpected number of bytes")
        os.remove(filename)
        exit()
    else:
        print("File received successfully")
        
    exit()

def main():
    sock = None
    try:
        host, port, req_file, dest_file = client_init(argv)
        address = convert_ip_address(host, port)
        validate_requested_file(req_file)
        validate_destination_file(dest_file)
        check_file_exists(dest_file)
        sock = create_socket()
        connect_to_server(address, sock, req_file)
        file_request = request_packet(req_file)
        send_file_request(file_request, sock)
        header = receive_header(sock)
        magic_num, packet_type, status, data_length = parse_response_packet(header)
        download_data(sock, dest_file, data_length)

    except SocketTimeout:
        print("ERROR: Receiving timed out")
    finally:
        if sock is not None:
            sock.close()

main()

