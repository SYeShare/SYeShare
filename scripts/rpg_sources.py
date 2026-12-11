"""Read-only RPG public sources. No ledger or publishing side effects."""
from datetime import date, datetime, timedelta, timezone
from html.parser import HTMLParser
import json
import re
import urllib.parse
import urllib.request

API = "https://api.github.com"
WEB = "https://github.com"
PAGE_LIMIT = 100

def owner_name(owner):
    if not isinstance(owner,str) or not re.fullmatch(r"[A-Za-z0-9-]{1,39}",owner):
        raise ValueError("Invalid GitHub owner")
    return owner

def iso_day(value):
    if not isinstance(value,str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise ValueError("Invalid ISO date")
    return date.fromisoformat(value)

def nonnegative(value, minimum=0):
    if type(value) is not int or value < minimum:
        raise ValueError("Invalid numeric source value")
    return value

def window(today=None):
    today = today or datetime.now(timezone.utc).date()
    end = today - timedelta(days=1)
    return end - timedelta(days=364), end

def days(start,end):
    return {start+timedelta(days=i) for i in range((end-start).days+1)}

class CalendarParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.cells = {}

    def handle_starttag(self,tag,attrs):
        values = dict(attrs)
        if tag != "td" or "ContributionCalendar-day" not in (values.get("class") or "").split():
            return
        # Empty alignment cells have no date; do not infer from their coordinates.
        if "data-date" not in values and "data-level" not in values:
            return
        day = iso_day(values.get("data-date"))
        level = values.get("data-level")
        if day in self.cells or level not in {"0","1","2","3","4"}:
            raise ValueError("Invalid or duplicate public calendar cell")
        self.cells[day] = level != "0"

def parse_year(html,year):
    parser = CalendarParser()
    parser.feed(html)
    parser.close()
    expected = days(date(year,1,1),date(year,12,31))
    if set(parser.cells) != expected:
        raise ValueError("Incomplete or unexpected calendar year")
    return parser.cells

def public_get(url):
    # Anonymous: never read environment tokens, browser cookies or private APIs.
    request = urllib.request.Request(url,headers={"User-Agent":"SYeShare-public-rpg/1.0","Accept":"application/vnd.github+json" if url.startswith(API+"/") else "text/html"})
    with urllib.request.urlopen(request,timeout=25) as response:
        if response.geturl() != url:
            raise ValueError("Unexpected source redirect")
        return response.read().decode("utf-8"), response.headers.get("Link","")

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        return None

def actions_fetch(owner,token):
    """Use the profile repository's Actions token only for approved REST GETs.
    Calendar HTML is always anonymous; no redirect carries authorization.
    """
    owner=owner_name(owner)
    if not isinstance(token,str) or not token:
        raise ValueError("Missing Actions token")
    opener=urllib.request.build_opener(NoRedirect())
    allowed=re.compile(r"/(?:users/"+re.escape(owner)+r"/repos|repos/"+re.escape(owner)+r"/[A-Za-z0-9_.-]+/releases|repositories/[1-9][0-9]*/releases)")
    def fetch(url):
        if url.startswith(WEB+"/"):
            return public_get(url)
        parsed=urllib.parse.urlsplit(url)
        if parsed.scheme!="https" or parsed.netloc!="api.github.com" or not allowed.fullmatch(parsed.path) or parsed.fragment:
            raise ValueError("Unexpected authenticated REST route")
        request=urllib.request.Request(url,headers={"User-Agent":"SYeShare-public-rpg/1.0",
            "Accept":"application/vnd.github+json","Authorization":"Bearer "+token})
        with opener.open(request,timeout=25) as response:
            return response.read().decode("utf-8"),response.headers.get("Link","")
    return fetch

def collect_calendar(owner, today=None, fetch=public_get, enabled=False, previous_end=None):
    """Only enable explicitly after reviewing public activity-day visibility."""
    owner = owner_name(owner)
    start,end = window(today)
    gap = None
    if previous_end is not None:
        previous = iso_day(previous_end)
        if previous > end:
            raise ValueError("Calendar cutoff precedes previous coverage")
        if previous + timedelta(days=1) < start:
            gap = {"from":(previous+timedelta(days=1)).isoformat(),"to":(start-timedelta(days=1)).isoformat()}
    base = {"source":"github-public-calendar-html","from":start.isoformat(),"to":end.isoformat(),"coverage_gap":gap}
    if not enabled:
        return {**base,"status":"unknown","active_dates":None,"coverage":None}
    cells = {}
    for year in range(start.year,end.year+1):
        url=f"{WEB}/users/{owner}/contributions?from={year}-01-01&to={year}-12-31"
        body,_ = fetch(url)
        cells.update(parse_year(body,year))
    required=days(start,end)
    if not required <= cells.keys():
        raise ValueError("Missing calendar dates")
    return {**base,"status":"complete","coverage":len(required),
            "active_dates":[d.isoformat() for d in sorted(required) if cells[d]]}

def parse_next(link,url,alternate_path=None):
    # GitHub's Link header is authoritative; follow only the expected endpoint
    # and sequential page. Missing next terminates a complete response.
    if not link:
        return None
    matches=re.findall(r'<([^>]+)>\s*;\s*rel="([^"]+)"',link)
    if not matches:
        raise ValueError("Invalid pagination Link header")
    nexts=[target for target,rel in matches if rel=="next"]
    if len(nexts)>1:
        raise ValueError("Duplicate next link")
    if not nexts:
        return None
    a,b=urllib.parse.urlsplit(url),urllib.parse.urlsplit(nexts[0])
    qa,qb=urllib.parse.parse_qs(a.query),urllib.parse.parse_qs(b.query)
    try:
        current=int(qa.pop("page",["1"])[0])
        following=qb.pop("page")
        valid=(len(following)==1 and int(following[0])==current+1 and qa==qb)
    except (KeyError,ValueError):
        valid=False
    # Release pagination may use GitHub's numeric repository path.
    if a.scheme!=b.scheme or a.netloc!=b.netloc or b.path not in {a.path,alternate_path} or b.fragment or not valid:
        raise ValueError("Unexpected next page")
    return nexts[0]

def pages(path,fetch,alternate_path=None):
    url=API+path
    for _ in range(PAGE_LIMIT):
        raw,link=fetch(url)
        batch=json.loads(raw)
        if not isinstance(batch,list):
            raise ValueError("Unexpected REST response")
        yield from batch
        url=parse_next(link,url,alternate_path)
        if url is None:
            return
    raise ValueError("Pagination limit exceeded; refusing partial data")

def unique_record(records,key,row):
    if key in records and records[key]!=row:
        raise ValueError("Conflicting duplicate source ID")
    records[key]=row

def collect_projects(owner,fetch=public_get):
    owner=owner_name(owner)
    repos={}
    names={}
    for row in pages(f"/users/{owner}/repos?type=owner&per_page=100&page=1",fetch):
        if not isinstance(row,dict) or row.get("owner",{}).get("login","").lower()!=owner.lower():
            raise ValueError("Unexpected repository owner")
        if row.get("private") is not False or row.get("visibility")!="public" or row.get("fork") is not False:
            continue
        name=row.get("name")
        if not isinstance(name,str) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,100}",name) or name in {".",".."}:
            raise ValueError("Invalid repository name")
        if name.lower()==owner.lower():
            continue
        rid=nonnegative(row.get("id"),1)
        stars=nonnegative(row.get("stargazers_count"))
        archived=row.get("archived")
        if type(archived) is not bool:
            raise ValueError("Invalid archived status")
        if name.lower() in names and names[name.lower()]!=rid:
            raise ValueError("Conflicting repository name")
        names[name.lower()]=rid
        unique_record(repos,rid,{"id":rid,"name":name,"stars":stars,"archived":archived})
    releases={}
    for rid in sorted(repos):
        slug=urllib.parse.quote(repos[rid]["name"],safe="")
        for row in pages(f"/repos/{owner}/{slug}/releases?per_page=100&page=1",fetch,f"/repositories/{rid}/releases"):
            if not isinstance(row,dict) or type(row.get("draft")) is not bool or type(row.get("prerelease")) is not bool:
                raise ValueError("Invalid release")
            if row["draft"] or row["prerelease"]:
                continue
            published=row.get("published_at")
            if not isinstance(published,str):
                raise ValueError("Missing formal release date")
            try:
                timestamp=datetime.fromisoformat(published.replace("Z","+00:00"))
                if timestamp.tzinfo is None:
                    raise ValueError("Missing release timezone")
                published=timestamp.astimezone(timezone.utc).isoformat()
            except ValueError as exc:
                raise ValueError("Invalid formal release timestamp") from exc
            release_id=nonnegative(row.get("id"),1)
            unique_record(releases,(rid,release_id),{"repo_id":rid,"id":release_id,"published_at":published})
    return {"status":"complete","repos":[repos[i] for i in sorted(repos)],
            "releases":[releases[i] for i in sorted(releases)],
            "stars":sum(r["stars"] for r in repos.values())}

def collect_snapshot(owner,today=None,fetch=public_get,calendar_enabled=False,previous_calendar_end=None):
    today=today or datetime.now(timezone.utc).date()
    projects=collect_projects(owner,fetch)
    calendar=collect_calendar(owner,today,fetch,calendar_enabled,previous_calendar_end)
    return {"schema":1,"owner":owner,"observed_on":today.isoformat(),
            "calendar":calendar,"projects":projects}
