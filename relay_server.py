import os
import socket
import threading

CONTROL_PORT = int(os.environ.get("CONTROL_PORT", "7000"))
PUBLIC_PORT = int(os.environ.get("PORT", "25565"))

host_ctrl_conn = None
pending_players = []
lock = threading.Lock()

def make_dual_server(port: int) -> socket.socket:
    try:
        return socket.create_server(("", port), family=socket.AF_INET6, dualstack_ipv6=True, backlog=128)
    except Exception:
        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        srv.bind(("0.0.0.0", port))
        srv.listen(128)
        return srv

def pipe(src: socket.socket, dst: socket.socket):
    try:
        while True:
            data = src.recv(32768)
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
        conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        role = b""
        while b"\n" not in role and len(role) < 64:
            chunk = conn.recv(64)
            if not chunk:
                break
            role += chunk
        cmd = role.strip().decode("utf-8", errors="ignore")
        if cmd == "HOST_MAIN":
            with lock:
                if host_ctrl_conn:
                    try:
                        host_ctrl_conn.close()
                    except Exception:
                        pass
                host_ctrl_conn = conn
            conn.sendall(b"OK\n")
            print("[RELAY] Host control connected", flush=True)
            while conn.recv(16):
                pass
        elif cmd == "HOST_DATA":
            with lock:
                player_sock = pending_players.pop(0) if pending_players else None
            if not player_sock:
                conn.close()
                return
            print("[RELAY] Bridging player to host", flush=True)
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
    srv = make_dual_server(CONTROL_PORT)
    print(f"[RELAY] Control listening on {CONTROL_PORT}", flush=True)
    while True:
        c, _ = srv.accept()
        threading.Thread(target=handle_control, args=(c,), daemon=True).start()

def public_loop():
    srv = make_dual_server(PUBLIC_PORT)
    print(f"[RELAY] Public listening on {PUBLIC_PORT}", flush=True)
    while True:
        player_sock, _ = srv.accept()
        player_sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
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
