import os
import socket
import threading

CONTROL_PORT = int(os.environ.get("CONTROL_PORT", "7000"))
PUBLIC_PORT = int(os.environ.get("PORT", "25565"))

host_ctrl_conn = None
pending_players = []
lock = threading.Lock()

def pipe(src: socket.socket, dst: socket.socket):
    try:
        while True:
            data = src.recv(16384)
            if not data:
                break
            dst.sendall(data)
    except Exception:
        pass
    finally:
        for s in (src, dst):
            try:
                s.close()
            except Exception:
                pass

def handle_control(conn: socket.socket):
    global host_ctrl_conn
    try:
        role = conn.recv(64).decode("utf-8", errors="ignore").strip()
        if role == "HOST_MAIN":
            with lock:
                if host_ctrl_conn:
                    try:
                        host_ctrl_conn.close()
                    except Exception:
                        pass
                host_ctrl_conn = conn
            conn.sendall(b"OK\n")
            while conn.recv(16):
                pass
        elif role == "HOST_DATA":
            with lock:
                player_sock = pending_players.pop(0) if pending_players else None
            if not player_sock:
                conn.close()
                return
            threading.Thread(target=pipe, args=(player_sock, conn), daemon=True).start()
            threading.Thread(target=pipe, args=(conn, player_sock), daemon=True).start()
        else:
            conn.close()
    except Exception:
        try:
            conn.close()
        except Exception:
            pass

def control_loop():
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("0.0.0.0", CONTROL_PORT))
    srv.listen(64)
    while True:
        c, _ = srv.accept()
        threading.Thread(target=handle_control, args=(c,), daemon=True).start()

def public_loop():
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("0.0.0.0", PUBLIC_PORT))
    srv.listen(64)
    while True:
        player_sock, _ = srv.accept()
        with lock:
            ctrl = host_ctrl_conn
            if not ctrl:
                player_sock.close()
                continue
            pending_players.append(player_sock)
        try:
            ctrl.sendall(b"OPEN\n")
        except Exception:
            with lock:
                if player_sock in pending_players:
                    pending_players.remove(player_sock)
            player_sock.close()

if __name__ == "__main__":
    threading.Thread(target=control_loop, daemon=True).start()
    public_loop()
