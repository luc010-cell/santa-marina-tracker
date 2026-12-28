"""Santa Marina booking-flow discovery monitor.
Uses a real browser to inspect public booking widgets. It does not book,
submit personal data, or infer availability from accommodation listings.
"""
import json
import re
from datetime import date, datetime, timezone
from pathlib import Path
from playwright.sync_api import sync_playwright

PROFILE = {
    "property": "Santa Marina Boutique Camping",
    "accommodation": "Premium Family (4+1)",
    "arrival_dates": ["2027-08-09", "2027-08-10", "2027-08-11", "2027-08-12"],
    "departure": "2027-08-26",
    "minimum_nights": 14,
    "adults": 2,
    "children_ages": [6, 10],
}
SOURCES = [
    {"name": "PiNCAMP / ADAC", "url": "https://www.pincamp.com/campings/santa-marina-boutique-camping",
     "labels": ["Premium Family (4+1)", "Premium Family"]},
    {"name": "ANWB Camping", "url": "https://www.anwbcamping.nl/campings/santa-marina-boutique-camping",
     "labels": ["Premium Familie (4+1)", "Premium Family (4+1)"]},
    {"name": "Campsited", "url": "https://www.campsited.com/en/campsites-croatia/istria/santa-marina-boutique-camping",
     "labels": ["Mobil home Premium Family", "Premium Family"]},
    {"name": "LuxCamp", "url": "https://lux-camp.pl/chorwacja/istria/camping-santa-marina-boutique",
     "labels": ["Premium Family"]},
    {"name": "DirectBooking.ro", "url": "https://croatia.directbooking.ro/cazare-boutique-camping-santa-marina-istria-oferta-rezervare-sejur-3264606.aspx",
     "labels": ["Premium Family", "4+1"]},
    {"name": "Official Santa Marina reservation form", "url": "https://www.santamarina-camping.com/booking-request",
     "labels": ["Premium Family", "Premium Family (4+1)"]},
    {"name": "VacanceSelect", "url": "https://www.vacanceselect.com/nl/camping/kroatie/istrie/boutique-santa-marina",
     "labels": ["Premium Family"]},
    {"name": "Allcamps", "url": "https://www.allcamps.nl/camping/kroatie/istrie/camping-santa-marina-boutique",
     "labels": ["Premium Family"]},
]

def months_until(target, today=None):
    """Aantal keer 'volgende maand' klikken vanaf de huidige maand."""
    today = today or date.today()
    t = date.fromisoformat(target)
    return max(0, (t.year - today.year) * 12 + t.month - today.month)


def parse_campsited_target(body, arrival, departure):
    """Zoek de Premium Family in de zoekresultaten van Campsited.

    Geeft de totaalprijs in EUR terug, of None als de accommodatie niet
    met exact deze data en bezetting wordt aangeboden.
    """
    a, d = date.fromisoformat(arrival), date.fromisoformat(departure)
    nights = f"({(d - a).days} nights)"
    parts = re.split(r"matching your selection", body, maxsplit=1)
    if len(parts) != 2:
        return None
    for block in re.split(r"\bRental\b", parts[1])[1:]:
        name = re.match(r"\s*\(([^\n]*)\)", block)
        if not name or not re.search(r"premium\s+famil", name[1], re.I) or "glamping" in name[1].lower():
            continue
        offer = block.split("Book now")
        if len(offer) < 2 or nights not in offer[0] or "2 adults, 2 children" not in offer[0]:
            continue
        price = re.findall(r"€\s?([0-9][0-9,]*)", offer[0])
        if price:
            return float(price[-1].replace(",", ""))
    return None


def inspect_page(browser, source, arrival_date=None):
    arrival_date = arrival_date or PROFILE["arrival_dates"][0]
    arrival_day = date.fromisoformat(arrival_date).day
    expected_start = date.fromisoformat(arrival_date).strftime("%d/%m/%y")
    expected_finish = date.fromisoformat(PROFILE["departure"]).strftime("%d/%m/%y")
    page = browser.new_page(locale="nl-NL")
    result = {"source": source["name"], "url": source["url"], "arrival_date": arrival_date}
    network_probe = []
    def record_response(response):
        try:
            request_url = response.url
            content_type = response.headers.get("content-type", "")
            relevant_url = any(word in request_url.lower() for word in ["age", "child", "guest", "booking", "search", "option", "availability"])
            if "json" in content_type.lower() or relevant_url:
                entry = {"url": request_url[:500], "status": response.status, "content_type": content_type[:120]}
                try:
                    body_text = response.text()
                    if body_text and ("json" in content_type.lower() or relevant_url):
                        entry["body_excerpt"] = body_text[:5000]
                except Exception as body_exc:
                    entry["body_error"] = str(body_exc)[:160]
                network_probe.append(entry)
                if len(network_probe) > 60:
                    del network_probe[:-60]
        except Exception as probe_exc:
            network_probe.append({"probe_error": str(probe_exc)[:160]})
    page.on("response", record_response)
    try:
        requested_url = source["url"].format(checkin=arrival_date, checkout=PROFILE["departure"])
        result["url"] = requested_url
        response = page.goto(requested_url, wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(5000)
        result["http_status"] = response.status if response else None
        result["final_url"] = page.url
        result["title"] = page.title()
        body = page.locator("body").inner_text(timeout=15000)
        result["accommodation_found"] = any(label.casefold() in body.casefold() for label in source["labels"])
        result["booking_controls"] = page.locator("button, a, input, select").evaluate_all("""els => els.map(e => ({
          tag:e.tagName, text:(e.innerText||e.getAttribute('aria-label')||e.value||'').trim().slice(0,100),
          type:e.getAttribute('type'), name:e.getAttribute('name'), id:e.id,
          href:e.href||null, placeholder:e.getAttribute('placeholder')
        })).filter(x => x.text || x.name || x.id || x.href).slice(0,160)""")
        result["forms"] = page.locator("form").evaluate_all("""els => els.map(f => ({
          action:f.action, method:f.method,
          fields:[...f.querySelectorAll('input,select,button')].map(e=>({tag:e.tagName,type:e.type||'',name:e.name||'',id:e.id||'',value:e.value||'',placeholder:e.placeholder||'',options:e.tagName==='SELECT'?[...e.options].map(o=>({text:(o.textContent||'').trim(),value:o.value})):[]}))
        }))""")
        result["booking_iframes"] = page.locator("iframe").evaluate_all("els => els.map(e => e.src).filter(Boolean)")
        if source["name"] == "PiNCAMP / ADAC":
            # Find the exact Premium Family (4+1) rental card and inspect its
            # date-picker entry point. Never infer a quote from generic prices.
            result["target_card_probe"] = page.locator("body").evaluate("""body => {
              const nodes=[...body.querySelectorAll('h1,h2,h3,h4,[role=heading]')];
              const matches=nodes.filter(e=>/premium\\s+family/i.test((e.innerText||'').trim()));
              return matches.map(e=>{
                let node=e, card=null;
                for(let i=0;i<8&&node;i++,node=node.parentElement){
                  const text=(node.innerText||'').trim().replace(/\\s+/g,' ');
                  if(/select dates|choose your travel dates/i.test(text) && text.length<5000){card=node;break;}
                }
                return {heading:(e.innerText||'').trim(),card_text:(card?.innerText||'').trim().replace(/\\s+/g,' ').slice(0,2500),
                  buttons:card?[...card.querySelectorAll('button,a')].map(b=>({text:(b.innerText||b.getAttribute('aria-label')||'').trim(),aria:b.getAttribute('aria-label')||'',href:b.href||null})):[]};
              });
            }""")
            try:
                # Click the date selector belonging to the exact target card only.
                clicked = page.evaluate("""() => {
                  const nodes=[...document.querySelectorAll('h1,h2,h3,h4,[role=heading]')];
                  const heading=nodes.find(e=>/premium\\s+family/i.test((e.innerText||'').trim()));
                  if(!heading)return {clicked:false,reason:'target heading not found'};
                  let node=heading, card=null;
                  for(let i=0;i<8&&node;i++,node=node.parentElement){
                    const t=(node.innerText||'').trim();
                    if(/select dates|choose your travel dates/i.test(t)&&t.length<5000){card=node;break;}
                  }
                  if(!card)return {clicked:false,reason:'target card/date button not found'};
                  const button=[...card.querySelectorAll('button')].find(b=>/select dates|view prices/i.test((b.innerText||'').trim()));
                  if(!button)return {clicked:false,reason:'date button not found in target card'};
                  button.click(); return {clicked:true,button:(button.innerText||'').trim()};
                }""")
                page.wait_for_timeout(1200)
                # The modal initially opens on Dec 2026; advance to Aug 2027.
                month_steps=[]
                for _ in range(months_until(arrival_date)):
                    nxt=page.locator('button[name="next-month"]')
                    if nxt.count()==0: break
                    nxt.first.click()
                    page.wait_for_timeout(180)
                    month_steps.append(page.locator('body').inner_text()[-1800:])
                selection_probe = {'attempted': False}
                try:
                    # Capture calendar day markup to identify stable date attributes.
                    days = page.locator('button[name="day"]')
                    selection_probe['day_button_count'] = days.count()
                    day_info = days.evaluate_all("""els => els.map((e,i)=>({
                      i, text:(e.innerText||'').trim(), disabled:e.disabled,
                      ariaDisabled:e.getAttribute('aria-disabled'),
                      title:e.getAttribute('title'),
                      date:e.getAttribute('data-date')||e.getAttribute('data-day')||'',
                      html:e.outerHTML.slice(0,700),
                      parent:(e.parentElement?.outerHTML||'').slice(0,1000)
                    }))""")
                    selection_probe['day_buttons'] = day_info
                    # Two adjacent month grids are rendered. Select the requested arrival day
                    # (not a hard-coded day) only when PiNCAMP marks it available.
                    aug_arrival = next((x['i'] for x in day_info[:31]
                                        if x['text']==str(arrival_day)
                                        and 'rdp-day_available' in x['html']), None)
                    if aug_arrival is not None:
                        days.nth(aug_arrival).click()
                        page.wait_for_timeout(500)
                        selection_probe['after_arrival_click'] = {
                          'calendar_text':page.locator('body').inner_text()[-1400:],
                          'buttons':page.locator('button[name="day"]').evaluate_all("els=>els.map((e,i)=>({i,text:(e.innerText||'').trim(),disabled:e.disabled,cls:e.className})).slice(0,35)")
                        }
                        fresh = page.locator('button[name="day"]')
                        fresh_info = fresh.evaluate_all("els=>els.map((e,i)=>({i,text:(e.innerText||'').trim(),disabled:e.disabled,cls:e.className}))")
                        # Departure dates can carry the "blocked" arrival class while
                        # still being selectable as the end of a stay. Only honor the
                        # actual disabled attribute here, then verify the resulting range.
                        aug26 = next((x['i'] for x in fresh_info[:31] if x['text']=='26' and not x['disabled']), None)
                        if aug26 is not None:
                            fresh.nth(aug26).click()
                            page.wait_for_timeout(500)
                            selection_probe['departure_clicked'] = True
                            selection_probe['after_departure_click'] = {
                              'calendar_text':page.locator('body').inner_text()[-1500:],
                              'day_states':page.locator('button[name="day"]').evaluate_all("els=>els.map((e,i)=>({i,text:(e.innerText||'').trim(),disabled:e.disabled,cls:e.className})).filter(x=>['9','10','11','12','25','26'].includes(x.text))")
                            }
                        else:
                            selection_probe['date_error'] = 'Aug 26 day button is disabled after selecting arrival'
                    else:
                        selection_probe['date_error'] = f'Aug {arrival_day} is not marked available in PiNCAMP calendar'
                    # Set child count to two, then select ages through the native
                    # select controls. The visible "Specify Age" option is not clickable.
                    inc = page.get_by_role('button', name='Increase')
                    selection_probe['increase_button_count'] = inc.count()
                    if inc.count() >= 2:
                        inc.nth(1).click()
                        page.wait_for_timeout(180)
                        page.get_by_role('button', name='Increase').nth(1).click()
                        page.wait_for_timeout(500)
                    selection_probe['age_selects'] = page.locator('select').evaluate_all("""els => els.map((e,i)=>({
                      i,id:e.id,name:e.name,value:e.value,visible:(()=>{const r=e.getBoundingClientRect();return r.width>0&&r.height>0})(),
                      options:[...e.options].map(o=>({text:(o.textContent||'').trim(),value:o.value})).slice(0,25)
                    })).filter(x=>x.options.some(o=>/Specify Age/i.test(o.text)))""")
                    age_selection = []
                    age_selects = page.locator('select').filter(has=page.locator('option', has_text='Specify Age'))
                    for idx, age in enumerate(PROFILE['children_ages']):
                        if age_selects.count() > idx:
                            sel = age_selects.nth(idx)
                            try:
                                sel.select_option(label=str(age))
                                age_selection.append({'age':age,'selected':True})
                            except Exception as age_exc:
                                age_selection.append({'age':age,'selected':False,'error':str(age_exc)[:180]})
                    selection_probe['age_selection'] = age_selection
                    selection_probe['attempted'] = True
                    selection_probe['visible_status'] = page.locator('body').inner_text()[-1800:]
                    selection_probe['age_selected_values'] = age_selects.evaluate_all("els=>els.map(e=>({value:e.value,label:e.selectedOptions[0]?.textContent?.trim()||''}))")
                    apply = page.get_by_role('button', name='Apply')
                    selection_probe['apply_enabled'] = apply.count() > 0 and apply.first.is_enabled()
                    if selection_probe['apply_enabled']:
                        apply.first.click()
                        page.wait_for_timeout(1800)
                        selection_probe['applied'] = True
                        selection_probe['post_apply_excerpt'] = page.locator('body').inner_text()[-5000:]
                        selection_probe['post_apply_url'] = page.url
                        selection_probe['post_apply_target_cards'] = page.locator('body').evaluate("""body => {
                          const nodes=[...body.querySelectorAll('h1,h2,h3,h4,[role=heading]')];
                          return nodes.filter(e=>/premium\\s+family/i.test((e.innerText||'').trim())).map(e=>{
                            let node=e, ancestors=[];
                            for(let i=0;i<7&&node;i++,node=node.parentElement){
                              const t=(node.innerText||'').trim().replace(/\\s+/g,' ');
                              if(t.length>20) ancestors.push({level:i,tag:node.tagName,cls:String(node.className||'').slice(0,160),text:t.slice(0,2200)});
                            }
                            return {heading:(e.innerText||'').trim(),ancestors};
                          });
                        }""")
                        selection_probe['post_apply_booking_controls'] = page.locator('button,a,[role=button]').evaluate_all("""els=>els.filter(e=>/book|select|availability|price|date/i.test((e.innerText||e.getAttribute('aria-label')||'').trim())).map(e=>({tag:e.tagName,text:(e.innerText||e.getAttribute('aria-label')||'').trim().slice(0,100),href:e.href||null,disabled:!!e.disabled})).slice(0,80)""")
                        selection_probe['post_apply_target_text_matches'] = page.locator('body').evaluate("""body => {
                          const norm=s=>(s||'').replace(/\\s+/g,' ').trim();
                          const els=[...body.querySelectorAll('body *')].filter(e=>{
                            const t=norm(e.innerText);
                            return /premium family/i.test(t) && t.length>20 && t.length<3500;
                          });
                          return els.filter(e=>!els.some(other=>other!==e && e.contains(other)))
                            .slice(0,20).map(e=>({tag:e.tagName,cls:String(e.className||'').slice(0,140),
                              text:norm(e.innerText).slice(0,3000),
                              buttons:[...e.querySelectorAll('button,a')].map(b=>({text:norm(b.innerText||b.getAttribute('aria-label')),href:b.href||null,disabled:!!b.disabled}))}));
                        }""");
                        selection_probe['post_apply_body_matches'] = page.locator('body').evaluate("""body => {
                          const t=(body.innerText||'').replace(/\\s+/g,' ');
                          const out=[]; let pos=-1;
                          while((pos=t.toLowerCase().indexOf('premium family',pos+1))>=0 && out.length<12)
                            out.push(t.slice(Math.max(0,pos-250),Math.min(t.length,pos+1300)));
                          return out;
                        }""");
                        selection_probe['post_apply_network_probe'] = network_probe[-12:];
                except Exception as selection_error:
                    selection_probe['error'] = str(selection_error)[:500]
                except Exception as selection_error:
                    selection_probe['error'] = str(selection_error)[:500]
                calendar_before=page.locator('body').inner_text()[-4500:]
                result["date_picker_probe"] = {
                  "click":clicked,
                  "month_steps":len(month_steps),
                  "calendar_before_selection":calendar_before,
                  "selection_probe":selection_probe,
                  "visible_fields":page.locator('input,select,button,[role=combobox]').evaluate_all("""els=>els.filter(e=>{const r=e.getBoundingClientRect();return r.width>0&&r.height>0;}).map(e=>({tag:e.tagName,text:(e.innerText||e.getAttribute('aria-label')||'').trim().slice(0,100),id:e.id||'',name:e.name||'',type:e.type||'',value:e.value||'',placeholder:e.placeholder||'',aria:e.getAttribute('aria-label')||''})).slice(-100)"""),
                  "body_excerpt":page.locator('body').inner_text()[-7000:]
                }
            except Exception as probe_exc:
                result["date_picker_probe_error"]=str(probe_exc)[:300]
        if source["name"] == "DirectBooking.ro":
            result["booking_form_probe"] = {
              "visible_fields":page.locator('input,select,button').evaluate_all("""els=>els.map(e=>({tag:e.tagName,text:(e.innerText||e.getAttribute('aria-label')||'').trim().slice(0,120),id:e.id||'',name:e.name||'',type:e.type||'',value:e.value||'',placeholder:e.placeholder||'',options:e.tagName==='SELECT'?[...e.options].map(o=>({text:o.text,value:o.value})).slice(0,50):[]})).slice(0,150)"""),
              "body_excerpt":page.locator('body').inner_text()[:9000]
            }
        if source["name"] == "LuxCamp":
            # Listing-only probe: capture the exact Premium Family card and
            # its displayed default dates/price, without treating that as a
            # match for the user's requested stay.
            result["target_card_probe"] = page.locator("h1,h2,h3,h4").evaluate_all("""els => els
              .filter(e => /premium\\s+family/i.test((e.innerText||'').trim()))
              .map(e => {
                let node=e, ancestors=[];
                for(let i=0;i<6&&node;i++,node=node.parentElement){
                  const text=(node.innerText||'').trim().replace(/\\s+/g,' ');
                  if(text.length>20) ancestors.push({level:i,tag:node.tagName,className:typeof node.className==='string'?node.className.slice(0,180):'',text:text.slice(0,2200)});
                }
                return {heading:(e.innerText||'').trim(),ancestors};
              })""")
            result["listing_only_warning"] = "Default listing dates/occupancy are not the requested stay; never use its price as a matching quote."
        result["network_probe"] = network_probe[:100]
        if source["name"] == "Campsited":
            # Inspect the loaded booking-widget JavaScript for the age selector's
            # data source and event wiring. Only short source excerpts are stored.
            result["javascript_probe"] = page.evaluate("""async () => {
              const urls = [...document.scripts].map(s => s.src).filter(Boolean).slice(0, 40);
              const patterns = [
                'search-widget-children-ages', 'children-ages', 'childrenAges',
                'childAge', 'ageOptions', 'vue-select', 'vs__dropdown',
                'search-widget-children', 'children_increment'
              ];
              const files = [];
              for (const url of urls) {
                try {
                  const response = await fetch(url, {credentials:'same-origin'});
                  if (!response.ok) {
                    files.push({url, status:response.status});
                    continue;
                  }
                  const source = await response.text();
                  const matches = [];
                  for (const term of patterns) {
                    let pos = -1, count = 0;
                    while ((pos = source.toLowerCase().indexOf(term.toLowerCase(), pos + 1)) >= 0 && count < 3) {
                      matches.push({term, excerpt:source.slice(Math.max(0,pos-350), Math.min(source.length,pos+650))});
                      count++;
                    }
                  }
                  if (matches.length) files.push({url, status:response.status, length:source.length, matches:matches.slice(0,12)});
                } catch (error) {
                  files.push({url, error:String(error).slice(0,180)});
                }
              }
              return {script_urls:urls, files:files.slice(0,20)};
            }""")
        # Capture the text belonging to each Campsited accommodation card so
        # the Premium Family product can be matched to its own booking control.
        if source["name"] == "Campsited":
            result["accommodation_cards"] = page.locator('[id^="accommodation-"][id$="-submit-btn"]').evaluate_all("""buttons => buttons.map(button => {
              let node = button;
              let candidates = [];
              for (let i=0; i<7 && node; i++, node=node.parentElement) {
                const text = (node.innerText || '').trim().replace(/\\s+/g, ' ');
                if (text.length > 30) candidates.push(text.slice(0, 1800));
              }
              return {button_id: button.id, card_text: candidates.sort((a,b)=>a.length-b.length)[0] || ''};
            })""")
            result["search_widget_controls"] = page.locator('[id^="search-widget-"]').evaluate_all("""els => els.map(e => ({
              tag:e.tagName, id:e.id, type:e.type||'', text:(e.innerText||e.getAttribute('aria-label')||'').trim().slice(0,120),
              value:e.value||'', placeholder:e.getAttribute('placeholder')||'', name:e.name||''
            }))""")
            result["date_related_controls"] = page.locator('button, input, [role="button"]').evaluate_all("""els => els.map(e => ({
              tag:e.tagName, id:e.id||'', type:e.type||'', text:(e.innerText||e.getAttribute('aria-label')||'').trim().slice(0,100),
              placeholder:e.getAttribute('placeholder')||'', aria:e.getAttribute('aria-label')||''
            })).filter(x => /date|arrival|departure|check.?in|check.?out|calendar/i.test([x.id,x.text,x.placeholder,x.aria].join(' '))).slice(0,80)""")
            # Open the date picker and inspect its rendered calendar. Do not
            # submit a search until the calendar's date-selection behavior is known.
            try:
                start_picker = page.locator("#search-widget-date-start-input")
                # The date field is a Vue-styled DIV; a normal Playwright click
                # can time out when the widget's transparent overlay intercepts it.
                # Dispatch the native click on the actual field, then allow Vue
                # to render the calendar before inspecting it.
                start_picker.evaluate("(el) => el.click()")
                page.wait_for_timeout(1800)
                result["calendar_after_checkin_click"] = {
                    "visible_text": page.locator("body").inner_text()[-7000:],
                    "visible_controls": page.locator("button, [role='button'], input").evaluate_all("""els => els.filter(e => {
                      const r=e.getBoundingClientRect(), s=getComputedStyle(e);
                      return r.width>0 && r.height>0 && s.visibility!=='hidden' && s.display!=='none';
                    }).map(e => ({
                      tag:e.tagName, id:e.id||'', role:e.getAttribute('role')||'',
                      text:(e.innerText||e.getAttribute('aria-label')||'').trim().slice(0,100),
                      aria:e.getAttribute('aria-label')||'', title:e.getAttribute('title')||'',
                      disabled:!!e.disabled, value:e.value||''
                    })).slice(-160)"""),
                    "calendar_markup": page.locator("body").evaluate("""e => {
                      const nodes=[...e.querySelectorAll('.daterangepicker, .drp-calendar, .calendar-table, .daterangepicker .prev, .daterangepicker .next')];
                      return nodes.slice(0,20).map(n=>({tag:n.tagName,cls:String(n.className).slice(0,160),text:(n.innerText||'').trim().slice(0,1200),html:n.outerHTML.slice(0,5000)}));
                    }"""),
                    "calendar_day_cells": page.locator(".daterangepicker td").evaluate_all("""els => els.map(e=>({
                      text:(e.innerText||'').trim(),cls:String(e.className),title:e.getAttribute('data-title'),
                      aria:e.getAttribute('aria-label'),html:e.outerHTML.slice(0,500)
                    })).slice(0,100)"""),
                    "calendar_nav": page.locator(".daterangepicker .prev, .daterangepicker .next").evaluate_all("""els => els.map(e=>({
                      cls:String(e.className),text:(e.innerText||'').trim(),html:e.outerHTML.slice(0,1000)
                    }))""")
                }
                # Probe the requested stay: move linked calendars to Aug/Sep 2027.
                try:
                    for _ in range(months_until(arrival_date)):
                        page.locator(".daterangepicker .drp-calendar.left .next").evaluate("(el) => el.click()")
                        page.wait_for_timeout(120)
                    result["calendar_after_navigation"] = page.locator(".daterangepicker").inner_text(timeout=5000)[:2500]
                    page.locator(".daterangepicker .drp-calendar.left td").filter(has_text=re.compile(rf"^\s*{arrival_day}\s*$")).first.evaluate("(el) => el.click()")
                    page.wait_for_timeout(250)
                    page.locator(".daterangepicker .drp-calendar.left td:not(.off):not(.disabled)").filter(has_text=re.compile(r"^\s*26\s*$")).first.evaluate("(el) => el.click()")
                    page.wait_for_timeout(800)
                    result["selected_dates_probe"] = {
                      "date_fields": page.locator("#search-widget-date-start-input, #search-widget-date-finish-input").evaluate_all("els => els.map(e=>({id:e.id,text:(e.innerText||'').trim(),value:e.value||''}))"),
                      "widget_text": page.locator("body").inner_text()[:2500]
                    }
                except Exception as date_exc:
                    result["date_selection_probe_error"] = str(date_exc)[:350]
                # Increase children to two and inspect any age selectors.
                try:
                    for _ in range(2):
                        page.locator("#search-widget-children-increment-btn").evaluate("(el) => el.click()")
                        page.wait_for_timeout(250)
                    age_inputs = page.locator('div[id^="search-widget-children-ages-input-"]')
                    age_selection = []
                    result["age_control_markup"] = []
                    for idx, wanted_age in enumerate(["6", "10"]):
                        if age_inputs.count() > idx:
                            control = page.locator(f"#search-widget-children-ages-input-{idx}")
                            result["age_control_markup"].append(control.evaluate("(el) => el.outerHTML"))
                            # Inspect Vue component instances without serializing circular objects.
                            # This reveals whether age options exist in component props/state before
                            # attempting to interact with the custom dropdown.
                            result.setdefault("age_vue_probe", []).append(control.evaluate("""root => {
                              const safe = value => {
                                if (value == null || typeof value === 'string' || typeof value === 'number' || typeof value === 'boolean') return value;
                                if (Array.isArray(value)) return value.slice(0, 60).map(safe);
                                if (typeof value === 'object') {
                                  const out = {};
                                  for (const key of Object.keys(value).slice(0, 50)) {
                                    const v = value[key];
                                    if (v == null || ['string','number','boolean'].includes(typeof v) || Array.isArray(v)) out[key] = safe(v);
                                    else if (typeof v === 'object') out[key] = {keys:Object.keys(v).slice(0, 30)};
                                  }
                                  return out;
                                }
                                return String(value);
                              };
                              const chain = [];
                              let node = root;
                              while (node && chain.length < 8) {
                                const inst = node.__vueParentComponent || node.__vue__ || null;
                                if (inst) {
                                  const props = inst.props || {};
                                  const state = inst.setupState || {};
                                  const data = inst.data || {};
                                  chain.push({
                                    name: inst.type?.name || inst.type?.__name || inst.type?.__file || 'anonymous',
                                    propKeys: Object.keys(props),
                                    props: safe(props),
                                    setupKeys: Object.keys(state),
                                    setup: safe(state),
                                    dataKeys: Object.keys(data),
                                    data: safe(data),
                                    optionKeys: Object.keys(inst.type?.props || {})
                                  });
                                }
                                node = node.parentElement;
                              }
                              const app = document.querySelector('#app')?.__vue_app__ || document.querySelector('[data-v-app]')?.__vue_app__ || null;
                              return {
                                componentChain: chain,
                                appFound: !!app,
                                appComponentName: app?._component?.name || app?._component?.__name || null,
                                vueSelectScripts: [...document.scripts].map(x=>x.src).filter(x=>/vue-select|chunk|app/i.test(x)).slice(0,30)
                              };
                            }"""))
                            # vue-select may react to pointer/mouse events rather than a synthetic click.
                            result.setdefault("age_event_probe", []).append(control.evaluate("""root => {
                              const toggle = root.querySelector('.vs__dropdown-toggle') || root;
                              const before = {expanded:toggle.getAttribute('aria-expanded'), open:root.classList.contains('vs--open')};
                              for (const type of ['pointerdown','mousedown','click']) {
                                toggle.dispatchEvent(new MouseEvent(type, {bubbles:true, cancelable:true, view:window}));
                              }
                              return {
                                before,
                                after:{expanded:toggle.getAttribute('aria-expanded'), open:root.classList.contains('vs--open')},
                                listbox:root.querySelector('[role="listbox"]')?.outerHTML.slice(0,3000) || null
                              };
                            }"""))
                            toggle = control.locator(".vs__dropdown-toggle")
                            if toggle.count():
                                toggle.evaluate("(el) => el.click()")
                            else:
                                control.evaluate("(el) => el.click()")
                            page.wait_for_timeout(900)
                            # Campsited links the custom dropdown through aria-owns.
                            # Read option textContent (innerText is empty in this headless widget)
                            # and click the matching Vue option by its generated ID.
                            listbox_id = toggle.get_attribute("aria-owns") if toggle.count() else None
                            option_data = page.locator(f"#{listbox_id} [role='option']").evaluate_all(
                                "els => els.map((el, index) => ({index, text:(el.textContent || '').trim(), id:el.id}))"
                            ) if listbox_id else []
                            option_texts = [item["text"] for item in option_data]
                            result.setdefault("age_dropdown_options", []).append(option_texts[:40])
                            result.setdefault("age_dropdown_state", []).append({
                                "toggle_found": bool(toggle.count()),
                                "listbox_id": listbox_id,
                                "option_count": len(option_data),
                                "active_selects": page.locator(".vs--open").count()
                            })
                            match = next((item for item in option_data if item["text"] == wanted_age), None)
                            if match:
                                option = page.locator(f"#{listbox_id} #{match['id']}")
                                # vue-select handles selection on mousedown, not a plain click.
                                option.dispatch_event("mousedown")
                                page.wait_for_timeout(500)
                                age_selection.append(wanted_age)
                            else:
                                age_selection.append("OPTION_NOT_FOUND")
                    # Apply the guest selector so the widget commits both selected child ages.
                    apply_guests = page.locator("#search-widget-guests-apply-btn")
                    if apply_guests.count():
                        apply_guests.evaluate("(el) => el.click()")
                        page.wait_for_timeout(500)
                    result["guest_age_probe"] = {
                      "widget_text": page.locator("body").inner_text()[:2500],
                      "guest_controls": page.locator('[id*="child"], [name*="child"], input, select').evaluate_all("""els => els.filter(e=>{const r=e.getBoundingClientRect();return r.width>0&&r.height>0;}).map(e=>({tag:e.tagName,id:e.id||'',name:e.name||'',type:e.type||'',value:e.value||'',text:(e.innerText||'').trim().slice(0,80),placeholder:e.placeholder||''})).slice(0,100)""")
                    }
                    age_values = age_inputs.evaluate_all("els => els.map(e => (e.querySelector('.vs__selected')?.textContent || '').trim())")
                    result["age_selection_attempts"] = age_selection
                    result["age_values_after_fill"] = age_values
                    date_fields = page.locator("#search-widget-date-start-input, #search-widget-date-finish-input").evaluate_all("els => els.map(e => (e.innerText||e.value||'').trim())")
                    result["date_fields_before_search"] = date_fields
                    if len(date_fields) == 2 and date_fields[0] == expected_start and date_fields[1] == expected_finish and age_values[:2] == ["6", "10"]:
                        page.locator("#search-widget-submit-btn").evaluate("(el) => el.click()")
                        page.wait_for_timeout(5000)
                        result["availability_search_result"] = {"url": page.url, "body_text": page.locator("body").inner_text()[:12000]}
                        price = parse_campsited_target(
                            page.locator("body").inner_text(), arrival_date, PROFILE["departure"])
                        if price is not None:
                            result.update({
                                "url": page.url,
                                "exact_target_card_seen": True,
                                "exact_dates_verified": True,
                                "exact_occupancy_verified": True,
                                "target_stay_status": "AVAILABLE_FOR_SELECTED_DATES",
                                "target_total_price_eur": price,
                            })
                    else:
                        result["availability_search_result"] = {"skipped":"Search guard: dates or ages did not match profile", "date_fields":date_fields, "age_values":age_values}
                except Exception as guest_exc:
                    result["guest_age_probe_error"] = str(guest_exc)[:250]
            except Exception as exc:
                result["calendar_inspection_error"] = str(exc)[:250]
        if source["name"] == "PiNCAMP / ADAC":
            matches = result.get("date_picker_probe", {}).get("selection_probe", {}).get("post_apply_body_matches", [])
            target_context = " ".join(matches).casefold()
            date_error = result.get("date_picker_probe", {}).get("selection_probe", {}).get("date_error", "")
            # A generic calendar message is not enough: only classify a stay when
            # the exact Premium Family card is present in the page evidence.
            card_probe = result.get("target_card_probe", [])
            exact_target_card_seen = any(
                "premium family" in (card.get("heading", "") + " " + card.get("card_text", "")).casefold()
                and "glamping" not in (card.get("heading", "") + " " + card.get("card_text", "")).casefold()
                for card in card_probe
            )
            if exact_target_card_seen and "these dates are fully booked" in target_context:
                result["target_stay_status"] = "FULLY_BOOKED_FOR_SELECTED_DATES"
            elif exact_target_card_seen and "show more prices" in target_context:
                result["target_stay_status"] = "PRICE_OR_BOOKING_OPTION_VISIBLE_REQUIRES_CARD_MATCH"
            else:
                result["target_stay_status"] = "NOT_VERIFIED"
            result["exact_target_card_seen"] = exact_target_card_seen
            if "not marked available" in date_error.casefold():
                result["calendar_note"] = date_error
        result["result"] = "BOOKING_WIDGET_INSPECTED" if result["accommodation_found"] else "ACCOMMODATION_LABEL_NOT_FOUND"
    except Exception as exc:
        result.update({"result": "SOURCE_ERROR", "error": str(exc)[:300]})
    finally:
        page.close()
    return result


def inspect_locale_markets(browser):
    """Probe Campsited language-market routes using one identical 14-night stay."""
    from urllib.parse import urlencode
    base_path = "/campsites-croatia/istria/santa-marina-boutique-camping"
    arrival, departure = "2027-08-12", PROFILE["departure"]
    query = urlencode([
        ("accommodationType", "accommodation"), ("numOfAdults", "2"),
        ("childAges[]", "6"), ("childAges[]", "10"),
        ("dateFrom", arrival), ("dateTo", departure),
        ("childAgesNotConfirmed", "false"),
    ])
    locales = [
        ("en", "English"), ("nl", "Dutch"), ("de", "German"),
        ("fr", "French"), ("it", "Italian"), ("es", "Spanish"),
        ("hr", "Croatian"), ("pl", "Polish"), ("sv", "Swedish"),
        ("da", "Danish"), ("no", "Norwegian"), ("fi", "Finnish"),
        ("cs", "Czech"), ("hu", "Hungarian"), ("sl", "Slovenian"),
    ]
    results = []
    for code, language in locales:
        page = browser.new_page(locale=code + "-" + code.upper())
        requested_url = "https://www.campsited.com/" + code + base_path + "?" + query
        item = {"locale": code, "language": language, "requested_url": requested_url,
                "arrival": arrival, "departure": departure, "adults": 2, "children_ages": [6, 10]}
        try:
            response = page.goto(requested_url, wait_until="domcontentloaded", timeout=45000)
            page.wait_for_timeout(2200)
            item["http_status"] = response.status if response else None
            item["final_url"] = page.url
            item["html_lang"] = page.locator("html").get_attribute("lang")
            item["title"] = page.title()
            body = page.locator("body").inner_text(timeout=12000)
            item["dates_present"] = "12/08/27" in body and "26/08/27" in body
            item["guests_present"] = "2 adults" in body.casefold() and "2 children" in body.casefold()
            buttons = page.locator('[id^="accommodation-"][id$="-submit-btn"]').evaluate_all("""buttons => buttons.map(button => {
              let node=button, candidates=[];
              for(let i=0;i<7&&node;i++,node=node.parentElement){
                const t=(node.innerText||'').trim().replace(/\\s+/g,' ');
                if(t.length>30)candidates.push(t.slice(0,1800));
              }
              return {button_id:button.id,card_text:candidates.sort((a,b)=>a.length-b.length)[0]||''};
            })""")
            target = [x for x in buttons if "premium family" in x["card_text"].casefold()
                      and "glamping" not in x["card_text"].casefold()]
            item["target_found"] = bool(target)
            item["target_cards"] = target
            item["prices_on_page"] = list(dict.fromkeys(re.findall(r"(?:€|£|\\$)\\s?[0-9][0-9.,]*", body)))[:30]
            item["locale_confirmed"] = ("/" + code + "/") in page.url
            if not item["locale_confirmed"]:
                item["note"] = "Locale redirected; not counted as a separate market."
            elif not item["dates_present"] or not item["guests_present"]:
                item["note"] = "Exact dates or occupancy not visibly retained; no price comparison."
            elif not target:
                item["note"] = "Exact Premium Family not returned; other accommodation prices excluded."
            else:
                item["note"] = "Exact target card found; inspect its total before comparing."
        except Exception as exc:
            item["error"] = str(exc)[:240]
        finally:
            page.close()
        results.append(item)
    return {
        "criteria": {"accommodation": PROFILE["accommodation"], "arrival": arrival,
                     "departure": departure, "nights": 14, "adults": 2,
                     "children_ages": [6, 10]},
        "markets_tested": len(results),
        "price_comparison_rule": "Compare only exact Premium Family cards with matching dates and occupancy.",
        "results": results,
        "comparison_status": "NO_COMPARABLE_TARGET_PRICES_YET"
    }


def verified_alert_facts(state):
    """Return only exact-target facts explicitly verified by a source."""
    facts = []
    for obs in state.get("observations", []):
        if obs.get("exact_target_card_seen") is not True:
            continue
        if obs.get("exact_dates_verified") is not True:
            continue
        status = str(obs.get("target_stay_status", "")).upper()
        if status in ("AVAILABLE_FOR_SELECTED_DATES", "BOOKABLE_FOR_SELECTED_DATES"):
            facts.append({
                "kind": "availability",
                "key": str(obs.get("arrival_date", "")),
                "label": "Premium Family (4+1) beschikbaar",
                "arrival": obs.get("arrival_date"),
                "departure": PROFILE["departure"],
                "source": obs.get("source"),
                "url": obs.get("url"),
            })
        price = obs.get("target_total_price_eur")
        if isinstance(price, (int, float)) and price > 0 and obs.get("exact_occupancy_verified") is True:
            facts.append({
                "kind": "price",
                "key": str(obs.get("arrival_date", "")),
                "price_eur": float(price),
                "label": "Exacte Premium Family-prijs",
                "arrival": obs.get("arrival_date"),
                "departure": PROFILE["departure"],
                "source": obs.get("source"),
                "url": obs.get("url"),
            })
    return facts


def send_apps_script_alerts(previous, current):
    """Send only newly verified availability or a lower exact-match EUR total via Google Apps Script."""
    import os
    import urllib.request
    import urllib.error

    endpoint = os.getenv("APPS_SCRIPT_WEBHOOK_URL", "").strip()
    secret = os.getenv("APPS_SCRIPT_SECRET", "").strip()
    recipient = os.getenv("ALERT_EMAIL", "Lucdingen010@gmail.com")
    if not endpoint or not secret:
        return {"status": "NOT_CONFIGURED", "sent": 0}

    old_facts = verified_alert_facts(previous or {})
    new_facts = verified_alert_facts(current)
    old_available = {(x["key"], x["source"]) for x in old_facts if x["kind"] == "availability"}
    old_prices = {}
    for item in old_facts:
        if item["kind"] == "price":
            old_prices[(item["key"], item["source"])] = item["price_eur"]

    alerts = []
    for item in new_facts:
        identity = (item["key"], item["source"])
        if item["kind"] == "availability" and identity not in old_available:
            alerts.append(item)
        elif item["kind"] == "price":
            old_price = old_prices.get(identity)
            if old_price is not None and item["price_eur"] < old_price:
                item["previous_price_eur"] = old_price
                alerts.append(item)

    if not alerts:
        return {"status": "CONFIGURED_NO_NEW_VERIFIED_ALERT", "sent": 0}

    lines = ["Er is een relevante wijziging gevonden voor jouw Santa Marina-zoekopdracht.", ""]
    for item in alerts:
        lines.append(item["label"])
        lines.append(f"Verblijf: {item.get('arrival')} t/m {item.get('departure')}")
        lines.append(f"Bron: {item.get('source')}")
        if item["kind"] == "price":
            lines.append(f"Nieuwe totaalprijs: €{item['price_eur']:.2f}")
            lines.append(f"Eerdere totaalprijs: €{item['previous_price_eur']:.2f}")
        if item.get("url"):
            lines.append(f"Bekijk: {item['url']}")
        lines.append("")

    payload = {
        "secret": secret,
        "to": recipient,
        "subject": "Santa Marina: nieuwe beschikbaarheid of lagere prijs",
        "body": "\\n".join(lines),
    }
    request = urllib.request.Request(
        endpoint,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            result = json.loads(response.read().decode("utf-8"))
        if result.get("ok") is True:
            return {"status": "SENT", "sent": len(alerts)}
        return {"status": "SEND_ERROR", "sent": 0, "error": str(result)[:500]}
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:500]
        return {"status": "SEND_ERROR", "sent": 0, "error": detail}
    except Exception as exc:
        return {"status": "SEND_ERROR", "sent": 0, "error": str(exc)[:500]}


def main():
    previous_state = json.loads(Path("state.json").read_text(encoding="utf-8")) if Path("state.json").exists() else {}
    observations = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        for source in SOURCES:
            if source["name"] in ("Campsited", "PiNCAMP / ADAC"):
                for arrival in PROFILE["arrival_dates"]:
                    observations.append(inspect_page(browser, source, arrival))
            else:
                observations.append(inspect_page(browser, source, PROFILE["arrival_dates"][0]))
        market_probe = inspect_locale_markets(browser)
        browser.close()
    state = {
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "status": "BOOKING_WIDGET_DISCOVERY",
        "message": "Public booking widgets inspected. No availability or prices are claimed until the date-selection flow is verified.",
        "search": PROFILE,
        "candidate_stays": [
            {"arrival": arrival, "departure": PROFILE["departure"],
             "nights": (date.fromisoformat(PROFILE["departure"]) - date.fromisoformat(arrival)).days}
            for arrival in PROFILE["arrival_dates"]
        ],
        "observations": observations,
        "european_market_probe": market_probe,
        "availability": (
            "UNAVAILABLE_FOR_ALL_CANDIDATE_DATES"
            if len([o for o in observations if o.get("source") == "PiNCAMP / ADAC"
                    and o.get("target_stay_status") == "FULLY_BOOKED_FOR_SELECTED_DATES"
                    and o.get("exact_target_card_seen") is True]) == len(PROFILE["arrival_dates"])
            else "PARTIALLY_UNAVAILABLE"
            if any(o.get("source") == "PiNCAMP / ADAC"
                   and o.get("target_stay_status") == "FULLY_BOOKED_FOR_SELECTED_DATES"
                   and o.get("exact_target_card_seen") is True for o in observations)
            else "NOT_VERIFIED"
        ),
        "prices": "NOT_VERIFIED",
        "european_market_comparison": "NOT_VERIFIED",
        "alerts": "NOT_CONFIGURED",
    }
    offers = [o for o in observations if o.get("target_stay_status") == "AVAILABLE_FOR_SELECTED_DATES"]
    if offers:
        state["availability"] = "AVAILABLE_FOR_SOME_DATES"
        state["prices"] = "VERIFIED_FOR_SOME_DATES"
    state["alerts"] = send_apps_script_alerts(previous_state, state)
    Path("state.json").write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(state, indent=2, ensure_ascii=False))

if __name__ == "__main__":
    main()
