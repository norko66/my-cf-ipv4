import re
import urllib.request
from bs4 import BeautifulSoup

headers = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    )
}

# 1. 抓取 wetest.vip 网页上的 IPv6
wetest_url = "https://www.wetest.vip/page/cloudflare/address_v6.html"
wetest_ipv6_list = []

try:
    req = urllib.request.Request(wetest_url, headers=headers)
    with urllib.request.urlopen(req, timeout=10) as response:
        html = response.read().decode("utf-8")

    soup = BeautifulSoup(html, "html.parser")
    rows = soup.find_all("tr")

    for row in rows:
        isp_td = row.find("td", {"data-label": "线路名称"})
        ip_td = row.find("td", {"data-label": "优选地址"})
        datacenter_td = row.find("td", {"data-label": "数据中心"})

        if isp_td and ip_td and datacenter_td:
            isp = isp_td.text.strip()
            ip = ip_td.text.strip()
            dc_raw = datacenter_td.text.strip()

            dc_match = re.search(r"([A-Z]{3})", dc_raw)
            dc = dc_match.group(1) if dc_match else dc_raw

            if ":" in ip:
                # CFNEW 兼容格式：IPv6 带端口必须使用方括号
                wetest_ipv6_list.append(f"[{ip}]:443#IPV6-{isp}-{dc}")

    print(f"成功抓取 wetest.vip {len(wetest_ipv6_list)} 条 IPv6 记录")
except Exception as e:
    print(f"wetest.vip 抓取失败: {e}")


# 2. 抓取 ipdb.030101.xyz/bestcfv6/ 网页上的 IPv6
import ipaddress
import html as html_lib

ipdb_url = "https://ipdb.030101.xyz/bestcfv6/"
ipdb_ipv6_list = []

# IPv6 候选匹配，随后使用 ipaddress 严格验证
ipv6_pattern = re.compile(
    r'(?<![0-9a-fA-F:])'
    r'(?:[0-9a-fA-F]{1,4}:){7}[0-9a-fA-F]{1,4}'
    r'|'
    r'(?<![0-9a-fA-F:])'
    r'(?:[0-9a-fA-F]{1,4}:){1,7}:'
    r'|'
    r'(?<![0-9a-fA-F:])'
    r'(?:[0-9a-fA-F]{1,4}:){1,6}:'
    r'[0-9a-fA-F]{1,4}'
    r'|'
    r'(?<![0-9a-fA-F:])'
    r'::(?:[0-9a-fA-F]{1,4}:?){0,7}'
)

try:
    req = urllib.request.Request(
        ipdb_url,
        headers={
            **headers,
            "Accept": "text/html,application/xhtml+xml"
        }
    )

    with urllib.request.urlopen(req, timeout=20) as response:
        raw_html = response.read().decode("utf-8", errors="replace")
        status_code = response.status
        final_url = response.geturl()

    decoded_html = html_lib.unescape(raw_html)

    # 同时检查网页原始内容和可见文本
    soup = BeautifulSoup(decoded_html, "html.parser")
    page_text = soup.get_text(" ", strip=True)
    search_text = decoded_html + "\n" + page_text

    seen_ips = set()

    for match in ipv6_pattern.finditer(search_text):
        candidate = match.group(0).strip()

        try:
            # 标准化 IPv6，避免同一地址不同写法重复
            normalized_ip = ipaddress.IPv6Address(candidate).compressed
        except ValueError:
            continue

        if normalized_ip not in seen_ips:
            seen_ips.add(normalized_ip)

            ipdb_ipv6_list.append(
                f"[{normalized_ip}]:443#BestCfIPV6"
            )

    print(f"IPDB HTTP 状态：{status_code}")
    print(f"IPDB 最终网址：{final_url}")
    print(f"IPDB 网页长度：{len(raw_html)}")
    print(f"IPDB IPv6 抓取数量：{len(ipdb_ipv6_list)}")

    if len(ipdb_ipv6_list) == 0:
        print("警告：没有提取到有效 IPv6，请检查网页是否返回验证页面或动态内容。")
        print("网页标题：", soup.title.get_text(strip=True) if soup.title else "无标题")
        print("网页内容预览：", page_text[:500])

except Exception as e:
    print(f"ipdb.030101.xyz 抓取失败：{type(e).__name__}: {e}")

# 3. 读取本地 IPv4 列表
ipv4_list = []

try:
    with open("best-cf-ipv4.txt", "r", encoding="utf-8") as f:
        for line in f:
            ip = line.strip()
            if ip:
                ipv4_list.append(ip)
except Exception as e:
    print(f"读取 IPv4 文件失败: {e}")

# 自定义优选域名列表
domain_list = [
    "123.cf.090227.xyz:443#CMLIU优选域名",
    "www.visa.cn:443#VISA官方优选域名",
    "mfa.gov.ua:443#乌克兰优选域名",
    "www.shopify.com:443#shopify优选域名",
    "store.ubi.com:443#育碧优选域名",
    "staticdelivery.nexusmods.com:443#MOD优选域名",
    "cloudflare-dl.byoip.top:443#NB优选域名",
    "cf.877774.xyz:443#秋名山优选域名",
    "saas.sin.fan:443#MIYU优选域名",
    "bestcf.030101.xyz:443#MINGYU移动优选域名",
    "cf.cloudflare.182682.xyz:443#WETEST优选域名",
    "shopify.com:443#shopify.com",
    "cookiebot.com:443#cookiebot.com",
    "nexusmods.com:443#优选nexusmods.com",
    "bluehost.com:443#优选bluehost.com",
    "glassdoor.com:443#优选glassdoor.com",
    "jimdo.com:443#优选jimdo.com",
    "mfa.gov.ua:443#优选mfa.gov.ua",
    "sage.com:443#优选sage.com",
    "staticdelivery.nexusmods.com:443#优选staticdelivery.nexusmods.com",
    "store.ubi.com:443#优选store.ubi.com",
    "www.speedtest.net:443#优选www.speedtest.net",
    "investor.apple.com:443#优选investor.apple.com",
    "markmonitor.com:443#优选markmonitor.com",
    "store.epicgames.com:443#优选store.epicgames.com",
    "mycareer.verizon.com:443#优选mycareer.verizon.com",
    "onetrust.com:443#优选onetrust.com",
    "www.visa.com:443#优选www.visa.com",
    "www.tpg.com:443#优选www.tpg.com",
    "www.wilshire.com:443#优选www.wilshire.com",
    "cloudflare-eth.com:443#优选cloudflare-eth.com",
    "cloudflare.dev:443#优选cloudflare.dev",
    "cloudflare.net:443#优选cloudflare.net",
    "r2.dev:443#优选r2.dev",
    "pages.dev:443#优选pages.dev",
    "cdnjs.com:443#优选cdnjs.com",
    "cloudflare-ech.com:443#优选cloudflare-ech.com",
    "skk.moe:443#优选skk.moe",
    "bestcf.030101.xyz:443#优选bestcf.030101.xyz",
    "cf.877774.xyz:443#优选cf.877774.xyz",
    "cf.090227.xyz:443#优选cf.090227.xyz",
    "thewoodflooringhub.co.uk:443#优选thewoodflooringhub.co.uk",
    "cloudflare.seeck.cn:443#三网 | cloudflare.seeck.cn",
    "ctcc.cloudflare.seeck.cn:443#电信 | ctcc.cloudflare.seeck.cn",
    "cmcc.cloudflare.seeck.cn:443#移动 | cmcc.cloudflare.seeck.cn",
    "cucc.cloudflare.seeck.cn:443#联通 | cucc.cloudflare.seeck.cn",
]

# 4. 按顺序合并所有数据： IPv4 -> 优选域名 -> IPv6节点 (Wetest + IPDB)
combined_results = []
combined_results.extend(ipv4_list)          # 1. 放入 IPv4
combined_results.extend(domain_list)        # 2. 放入 优选域名
combined_results.extend(wetest_ipv6_list)   # 3. 放入 IPv6 (wetest)
combined_results.extend(ipdb_ipv6_list)     # 4. 放入 IPv6 (ipdb)

# 5. 按 IP / 域名去重，不再对节点名称进行编号
import ipaddress

final_results = []
seen_endpoints = set()

for item in combined_results:
    if not item.strip():
        continue

    endpoint = item.split("#", 1)[0].strip()

    try:
        # IPv6：[地址]:端口
        if endpoint.startswith("["):
            host, port = endpoint[1:].split("]:", 1)
            normalized_host = ipaddress.IPv6Address(host).compressed
            unique_key = f"[{normalized_host}]:{port}"

        # IPv4 或域名：地址:端口
        else:
            host, port = endpoint.rsplit(":", 1)

            try:
                normalized_host = str(ipaddress.IPv4Address(host))
            except ValueError:
                normalized_host = host.rstrip(".").lower()

            unique_key = f"{normalized_host}:{port}"

    except (ValueError, IndexError):
        print(f"跳过无效节点：{item}")
        continue

    if unique_key not in seen_endpoints:
        seen_endpoints.add(unique_key)
        final_results.append(item)

# 写入文件，保留原始顺序和节点名称
with open("best-cf-ip.txt", "w", encoding="utf-8", newline="\n") as f:
    f.write("\n".join(final_results) + "\n")

print(
    f"合并完成！按 [IPv4 -> DOMAIN -> IPv6] 顺序排列，"
    f"共写入 {len(final_results)} 条唯一节点记录。"
)
