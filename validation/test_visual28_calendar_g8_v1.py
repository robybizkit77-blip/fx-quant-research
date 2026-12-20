import unittest
import datetime as dt
from tools.visual28_calendar_g8_v1 import parse_ics,parse_rba,parse_snb,parse_boj,parse_statcan,collect_additional,apply_additional
from tools.visual28_calendar_review_v1 import encode,get

class CalendarG8(unittest.TestCase):
    def test_ons_confirmed_only_and_duplicate_timeseries(self):
        raw=b"BEGIN:VCALENDAR\nBEGIN:VEVENT\nSUMMARY:GDP monthly estimate, UK: November 2026\nDTSTART:20270115T070000Z\nSTATUS:Confirmed\nEND:VEVENT\nBEGIN:VEVENT\nSUMMARY:GDP monthly estimate time series\nDTSTART:20270115T070000Z\nSTATUS:Confirmed\nEND:VEVENT\nBEGIN:VEVENT\nSUMMARY:Consumer price inflation\nDTSTART:20270120T070000Z\nSTATUS:Provisional\nEND:VEVENT\nEND:VCALENDAR"
        rows=parse_ics(raw,"cal_auto_ons")
        self.assertEqual(len(rows),1);self.assertEqual(rows[0]["row"][:4],["2027-01-15","08:00","GBP","PIL mensile reale"])
    def test_eurostat_no_invented_time(self):
        raw=b"BEGIN:VCALENDAR\nBEGIN:VEVENT\nSUMMARY:Industrial production\nDTSTART;VALUE=DATE:20270114\nEND:VEVENT\nEND:VCALENDAR"
        self.assertEqual(parse_ics(raw,"cal_auto_eurostat")[0]["row"][1],"Da definire")
    def test_boj_year_rollover(self):
        raw=b"<p>last update: December 18, 2026</p><table><tr><th>Date</th><th>Time</th><th>Title</th></tr><tr><td>Dec. 28</td><td>8:50</td><td>Summary of Opinions at the Monetary Policy Meeting</td></tr><tr><td>Jan. 5</td><td>8:50</td><td>Monetary Base (Dec.)</td></tr></table>"
        rows=parse_boj(raw,"cal_auto_boj");self.assertEqual([x["row"][:2] for x in rows],[["2026-12-28","00:50"],["2027-01-05","00:50"]])
    def test_snb_local_clock(self):
        raw=b'<a href="/public/ical/event/en/abc.ics">07.01.2027 09:30 Summary of monetary policy discussion</a>'
        self.assertEqual(parse_snb(raw,"cal_auto_snb")[0]["row"][:2],["2027-01-07","09:30"])
    def test_statcan_timezone_and_period(self):
        raw=b'<p>December 21, 2026 to January 1, 2027. 8:30 a.m. Eastern</p><div class="calendar"><h3 class="hd1">December 23</h3><hr/><ol><li><div class="rtitle">Gross domestic product by industry, October 2026</div></li></ol></div>'
        self.assertEqual(parse_statcan(raw,"cal_auto_statcan")[0]["row"][:3],["2026-12-23","14:30","CAD"])
    def test_statsnz_crosses_previous_rome_day_and_retains_period(self):
        raw=b"BEGIN:VCALENDAR\nBEGIN:VEVENT\nSUMMARY:Consumers price index: December 2026 quarter\nDTSTART;TZID=Pacific/Auckland:20270127T104500\nEND:VEVENT\nEND:VCALENDAR"
        row=parse_ics(raw,"cal_auto_statsnz")[0]["row"]
        self.assertEqual(row[:5],["2027-01-26","22:45","NZD","CPI · inflazione al consumo","Trimestre concluso a dicembre 2026"])
    def test_statsnz_winter_offset(self):
        raw=b"BEGIN:VCALENDAR\nBEGIN:VEVENT\nSUMMARY:Employment indicators: May 2027\nDTSTART;TZID=Pacific/Auckland:20270610T104500\nEND:VEVENT\nEND:VCALENDAR"
        row=parse_ics(raw,"cal_auto_statsnz")[0]["row"]
        self.assertEqual(row[:3],["2027-06-10","00:45","NZD"])
    def test_source_failure_keeps_receipt(self):
        p={"cal_auto_snb":{"checked":"2026-12-20","end":"2027-01-07","events":[]}}
        def fail(url):raise OSError("blocked")
        rows,errors=collect_additional("2026-12-21","2027-02-04",fail,p)
        self.assertEqual(rows,p);self.assertEqual(len(errors),7)
    def test_overlay_does_not_duplicate_reviewed_rows(self):
        old=["2027-01-07","09:30","CHF","Sintesi della discussione di politica monetaria SNB","x","manual",True,None,None,None,"comunicazione","","x"]
        auto=old.copy();auto[5]="cal_auto_snb"
        payload=b"const calendarEvents="+encode([old])+b";const calendarCoverage="+encode({"end":"2027-01-05","quality":"manual"})+b";const calendarSources="+encode({"manual":["SNB","https://www.snb.ch"]})+b";"
        receipt={"checked":"2026-12-20","end":"2027-02-03","additional":{"cal_auto_snb":{"checked":"2026-12-20","end":"2027-01-07","sha256":"a"*64,"events":[{"family":auto[3],"row":auto}]}}}
        out=apply_additional(payload,receipt)
        self.assertEqual(get(out,"calendarEvents")[0],[old])
