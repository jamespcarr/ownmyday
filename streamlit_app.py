import streamlit as st
from supabase import create_client
from datetime import date, datetime, timedelta, time
from collections import defaultdict

st.set_page_config(page_title="OwnMyDay", page_icon="✅", layout="centered")

@st.cache_resource
def db():
    return create_client(st.secrets["SUPABASE_URL"], st.secrets["SUPABASE_SECRET_KEY"])

def rows(table, columns="*"):
    return db().table(table).select(columns).execute().data or []

def get_targets():
    data = db().table("targets").select("target_wake,target_leave,target_bed").order("updated_at", desc=True).limit(1).execute().data or []
    return data[0] if data else {"target_wake":"07:00:00","target_leave":"08:00:00","target_bed":"22:45:00"}

def save_targets(wake, leave, bed):
    db().table("targets").insert({"target_wake":wake,"target_leave":leave,"target_bed":bed}).execute()

def shower_dates():
    return {r["shower_date"] for r in rows("shower_plan", "shower_date")}

def save_shower_plan(selected, displayed):
    existing = shower_dates()
    add = selected - existing
    remove = (existing & displayed) - selected
    if add:
        db().table("shower_plan").insert([{"shower_date":d} for d in sorted(add)]).execute()
    for d in remove:
        db().table("shower_plan").delete().eq("shower_date", d).execute()

def all_checkins():
    return db().table("checkins").select("checkin_date,period,item,done,target_wake,target_leave,target_bed,created_at").order("checkin_date", desc=True).execute().data or []

def completed_periods():
    result=defaultdict(set)
    for r in all_checkins():
        try: result[date.fromisoformat(r["checkin_date"])].add(r["period"])
        except Exception: pass
    return result

def save_checkin(period, answers):
    ds=date.today().isoformat(); t=get_targets()
    db().table("checkins").delete().eq("checkin_date",ds).eq("period",period).execute()
    payload=[{"checkin_date":ds,"period":period,"item":item,"done":done,"target_wake":t["target_wake"],"target_leave":t["target_leave"],"target_bed":t["target_bed"]} for item,done in answers.items()]
    db().table("checkins").insert(payload).execute()

def parse_time(value, fallback):
    try: return datetime.strptime(value[:5], "%H:%M").time()
    except Exception: return fallback

def fmt(value): return value.strftime("%I:%M %p").lstrip("0")
def yn(label,key): return st.radio(label,["Yes","No"],horizontal=True,index=None,key=key)

st.markdown('<style>.block-container{max-width:820px}.stButton button{min-height:48px;border-radius:12px}</style>',unsafe_allow_html=True)
st.title("OwnMyDay"); st.caption("Build your routine. Own your day.")

try:
    db()
except Exception as e:
    st.error("OwnMyDay could not connect to its database. Check the Streamlit Secrets settings.")
    st.stop()

page=st.sidebar.radio("Go to",["Today","My Targets","Shower Plan","My Progress","Parent View"])

if page=="My Targets":
    st.header("🎯 My Targets"); t=get_targets()
    wake=st.time_input("⏰ Get up by",parse_time(t["target_wake"],time(7,0)),step=300)
    leave=st.time_input("🎒 Leave by",parse_time(t["target_leave"],time(8,0)),step=300)
    bed=st.time_input("🛏️ Bed by",parse_time(t["target_bed"],time(22,45)),step=300)
    if st.button("Save targets",type="primary",use_container_width=True):
        save_targets(wake.strftime("%H:%M:%S"),leave.strftime("%H:%M:%S"),bed.strftime("%H:%M:%S")); st.success("Targets saved permanently."); st.rerun()

elif page=="Today":
    school_day=date.today().weekday()<5; completed=completed_periods()[date.today()]; t=get_targets()
    wake=parse_time(t["target_wake"],time(7)); leave=parse_time(t["target_leave"],time(8)); bed=parse_time(t["target_bed"],time(22,45))
    st.header("Today’s plan")
    c1,c2=st.columns(2)
    c1.metric("🌅 Morning","— Skipped" if not school_day else ("✅ Done" if "Morning" in completed else "⏳ To do"))
    c2.metric("🌙 Night","— Skipped" if not school_day else ("✅ Done" if "Night" in completed else "⏳ To do"))
    if not school_day: st.info("🌿 No school routine today.")
    else:
        morning,night=st.tabs(["🌅 Morning","🌙 Night"])
        with morning:
            if "Morning" in completed: st.success("✅ Morning complete.")
            else:
                st.info(f"Get up by **{fmt(wake)}** · Leave by **{fmt(leave)}**")
                a=yn("Got up without being asked","a"); b=yn(f"Got up by {fmt(wake)}","b"); c=yn("Brushed teeth","c"); d=yn(f"Left by {fmt(leave)}","d")
                if st.button("Save morning",type="primary",use_container_width=True):
                    if None in (a,b,c,d): st.warning("Answer all four.")
                    else: save_checkin("Morning",{"Got up independently":a=="Yes","Got up on time":b=="Yes","Morning teeth":c=="Yes","Left on time":d=="Yes"}); st.rerun()
        with night:
            if "Night" in completed: st.success("✅ Night complete.")
            else:
                st.info(f"Bed by **{fmt(bed)}**")
                a=yn("Brushed teeth","na"); b=yn(f"In bed by {fmt(bed)}","nb"); values=[a,b]; answers={"Night teeth":a=="Yes","Bed on time":b=="Yes"}
                if date.today().isoformat() in shower_dates():
                    c=yn("Showered","ns"); values.append(c); answers["Showered"]=c=="Yes"
                if st.button("Save night",type="primary",use_container_width=True):
                    if None in values: st.warning("Answer every question.")
                    else: save_checkin("Night",answers); st.rerun()

elif page=="Shower Plan":
    st.header("🚿 Shower Plan"); existing=shower_dates(); selected=set(existing); start=date.today()-timedelta(days=date.today().weekday()); displayed=set()
    for week in range(2):
        st.subheader("This week" if week==0 else "Next week"); columns=st.columns(7)
        for i,column in enumerate(columns):
            d=start+timedelta(days=week*7+i); ds=d.isoformat(); displayed.add(ds)
            with column:
                st.caption(d.strftime("%a\n%b %d")); checked=st.checkbox("🚿",value=ds in existing,key=ds)
                if checked: selected.add(ds)
                else: selected.discard(ds)
    if st.button("Save plan",type="primary",use_container_width=True): save_shower_plan(selected,displayed); st.success("Plan saved permanently."); st.rerun()

elif page=="My Progress":
    st.header("📈 My Progress"); period=st.radio("Period",[7,30],horizontal=True); cutoff=date.today()-timedelta(days=period-1); filtered=[]
    for r in all_checkins():
        try: d=date.fromisoformat(r["checkin_date"])
        except Exception: continue
        if cutoff<=d<=date.today() and d.weekday()<5: filtered.append(r)
    by=defaultdict(lambda:[0,0])
    for r in filtered: by[r["item"]][0]+=int(bool(r["done"])); by[r["item"]][1]+=1
    if not by: st.info("No school-day check-ins yet.")
    for item,(yes,total) in by.items():
        pct=round(yes/total*100); st.write(f"**{item}** {pct}%"); st.progress(pct)

else:
    st.header("👨‍👩‍👦 Parent Dashboard")
    if not st.session_state.get("parent_unlocked"):
        pin=st.text_input("Parent PIN",type="password")
        if st.button("Unlock",type="primary"):
            if pin==str(st.secrets.get("parent_pin","")): st.session_state.parent_unlocked=True; st.rerun()
            else: st.error("Incorrect PIN")
        st.stop()
    if st.button("Lock"): st.session_state.parent_unlocked=False; st.rerun()
    checkins=all_checkins(); st.write(f"Check-in records: **{len(checkins)}**")
    grouped=defaultdict(dict)
    for r in checkins: grouped[r["checkin_date"]][r["item"]]="Yes" if r["done"] else "No"
    for ds in sorted(grouped,reverse=True):
        with st.expander(ds):
            for item,value in grouped[ds].items(): st.write(f"**{item}:** {value}")
