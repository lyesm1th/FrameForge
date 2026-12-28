"""Optional, time-limited HTTPS listener sharing the existing queue."""
import base64,ipaddress,secrets,ssl,time,threading
from http.server import ThreadingHTTPServer

def create(handler,interface,cert,key,port=8766,*,testing=False):
    net=ipaddress.IPv4Interface(interface)
    if testing:
        if not net.ip.is_loopback:raise ValueError()
    elif net.network.prefixlen<16 or not any(net.network.subnet_of(ipaddress.ip_network(n)) for n in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16')):
        raise ValueError('Private subnet required')
    ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.minimum_version=ssl.TLSVersion.TLSv1_2
    ctx.load_cert_chain(cert,key)
    code=secrets.token_hex(8)
    token=b'Basic '+base64.b64encode(('studio:'+code).encode())
    deadline=time.monotonic()+1800
    class Phone(handler):
        remote=True
        def valid(self):
            host=f'{net.ip}:{self.server.server_port}'
            return (self.headers.get('Host')==host and self.headers.get('Sec-Fetch-Site','none') in ('same-origin','none')
                    and self.headers.get('Origin','https://'+host)=='https://'+host)
        def parse_request(self):
            if not super().parse_request():return False
            if not self.valid() or time.monotonic()>deadline or ipaddress.ip_address(self.client_address[0]) not in net.network:
                if self.command=='POST' and self.headers.get('Content-Length','').isdigit() and len(self.headers['Content-Length'])<12:
                    self.rfile.read(min(16384,int(self.headers['Content-Length'])))
                self.send_error(403)
                return False
            if not secrets.compare_digest(self.headers.get('Authorization','').encode(),token):
                self.send_response(401)
                self.send_header('WWW-Authenticate','Basic realm="FrameForge"')
                self.end_headers()
                return False
            if self.command=='POST' and self.path not in ('/point','/dictate','/create','/retry','/revision','/approve','/schedule','/metrics'):
                if self.command=='POST' and self.headers.get('Content-Length','').isdigit() and len(self.headers['Content-Length'])<12:
                    self.rfile.read(min(16384,int(self.headers['Content-Length'])))
                self.send_error(403)
                return False
            if self.path=='/connections':
                self.reply(dict(saved=False,local=[],router='Тільки локально',online=False))
                return False
            return True
    class Server(ThreadingHTTPServer):
        allow_reuse_address=False
        def finish_request(self,sock,client):
            sock.settimeout(8)
            try:
                with ctx.wrap_socket(sock,server_side=True) as tls:
                    super().finish_request(tls,client)
            except (OSError,TimeoutError):pass
    return Server((str(net.ip),port),Phone),code

active=None
guard=threading.Lock()
def switch(handler,folder,enable):
    global active
    with guard:
        if active:
            active.shutdown()
            active.server_close()
            active=None
        if not enable:return dict(message='Wi-Fi вимкнено')
        interface=(folder/'interface.txt').read_text(encoding='utf-8-sig').strip()
        server,code=create(handler,interface,folder/'tls.pem',folder/'tls.key')
        active=server
        threading.Thread(target=server.serve_forever,daemon=True).start()
        def expire():
            global active
            with guard:
                if active is server:
                    server.shutdown()
                    server.server_close()
                    active=None
        t=threading.Timer(1800,expire)
        t.daemon=True
        t.start()
        return dict(message=f'https://{server.server_address[0]}:8766/ · studio · {code} · 30 хв')
