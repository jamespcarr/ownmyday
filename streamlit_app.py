import streamlit as st, csv
from pathlib import Path
from datetime import date,datetime,timedelta,time
from collections import defaultdict
st.set_page_config(page_title='OwnMyDay',page_icon='✅',layout='centered')
D=Path('data.csv');S=Path('showers.csv');T=Path('settings.csv'); F=['date','period','item','done','wake','leave','bed']
def read(p):
 if not p.exists(): return []
 try:
  with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
 except:return []
def write(p,fields,rows):
 with p.open('w',encoding='utf-8',newline='') as f:w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)
def setting(k,d):
 for r in read(T):
  if r.get('key')==k:return r.get('value',d)
 return d
def settings(v):
 rows=[r for r in read(T) if r.get('key') not in v]+[{'key':k,'value':x} for k,x in v.items()];write(T,['key','value'],rows)
def tm(v,d):
 try:return datetime.strptime(v,'%H:%M').time()
 except:return d
def fmt(v):return v.strftime('%I:%M %p').lstrip('0')
def showers():return {r['date'] for r in read(S) if r.get('date')}
def done():
 x=defaultdict(set)
 for r in read(D):
  try:x[datetime.strptime(r['date'],'%Y-%m-%d').date()].add(r['period'])
  except:pass
 return x
def save(period,a):
 ds=str(date.today()); rows=[r for r in read(D) if not(r.get('date')==ds and r.get('period')==period)]
 rows += [{'date':ds,'period':period,'item':k,'done':str(v),'wake':setting('wake','07:00'),'leave':setting('leave','08:00'),'bed':setting('bed','22:45')} for k,v in a.items()];write(D,F,rows)
def yn(q,k):return st.radio(q,['Yes','No'],horizontal=True,index=None,key=k)
st.markdown('<style>.block-container{max-width:820px}.stButton button{min-height:48px;border-radius:12px}</style>',unsafe_allow_html=True)
st.title('OwnMyDay');st.caption('Build your routine. Own your day.')
p=st.sidebar.radio('Go to',['Today','My Targets','Shower Plan','My Progress','Parent View'])
if p=='My Targets':
 st.header('🎯 My Targets');w=st.time_input('⏰ Get up by',tm(setting('wake','07:00'),time(7)));l=st.time_input('🎒 Leave by',tm(setting('leave','08:00'),time(8)));b=st.time_input('🛏️ Bed by',tm(setting('bed','22:45'),time(22,45)))
 if st.button('Save targets',type='primary',use_container_width=True):settings({'wake':w.strftime('%H:%M'),'leave':l.strftime('%H:%M'),'bed':b.strftime('%H:%M')});st.success('Targets saved.')
elif p=='Today':
 school=date.today().weekday()<5; d=done()[date.today()]; w=tm(setting('wake','07:00'),time(7));l=tm(setting('leave','08:00'),time(8));b=tm(setting('bed','22:45'),time(22,45))
 st.header('Today’s plan');c1,c2=st.columns(2);c1.metric('🌅 Morning','— Skipped' if not school else ('✅ Done' if 'Morning'in d else '⏳ To do'));c2.metric('🌙 Night','— Skipped' if not school else ('✅ Done' if 'Night'in d else '⏳ To do'))
 if not school:st.info('🌿 No school routine today.')
 else:
  am,pm=st.tabs(['🌅 Morning','🌙 Night'])
  with am:
   if 'Morning'in d:st.success('✅ Morning complete.')
   else:
    st.info(f'Get up by **{fmt(w)}** · Leave by **{fmt(l)}**');a=yn('Got up without being asked','a');x=yn(f'Got up by {fmt(w)}','x');t=yn('Brushed teeth','t');z=yn(f'Left by {fmt(l)}','z')
    if st.button('Save morning',type='primary',use_container_width=True):
     if None in(a,x,t,z):st.warning('Answer all four.')
     else:save('Morning',{'Got up independently':a=='Yes','Got up on time':x=='Yes','Morning teeth':t=='Yes','Left on time':z=='Yes'});st.rerun()
  with pm:
   if 'Night'in d:st.success('✅ Night complete.')
   else:
    st.info(f'Bed by **{fmt(b)}**');t=yn('Brushed teeth','nt');x=yn(f'In bed by {fmt(b)}','nb');vals=[t,x];ans={'Night teeth':t=='Yes','Bed on time':x=='Yes'}
    if str(date.today()) in showers():q=yn('Showered','sh');vals.append(q);ans['Showered']=q=='Yes'
    if st.button('Save night',type='primary',use_container_width=True):
     if None in vals:st.warning('Answer every question.')
     else:save('Night',ans);st.rerun()
elif p=='Shower Plan':
 st.header('🚿 Shower Plan');old=showers();pick=set(old);start=date.today()-timedelta(days=date.today().weekday())
 for wk in range(2):
  st.subheader('This week' if wk==0 else 'Next week');cols=st.columns(7)
  for i,c in enumerate(cols):
   dt=start+timedelta(days=wk*7+i)
   with c:
    st.caption(dt.strftime('%a\n%b %d'));v=st.checkbox('🚿',value=str(dt) in old,key=str(dt));pick.add(str(dt)) if v else pick.discard(str(dt))
 if st.button('Save plan',type='primary',use_container_width=True):write(S,['date'],[{'date':x}for x in sorted(pick)]);st.success('Plan saved.')
elif p=='My Progress':
 st.header('📈 My Progress');days=st.radio('Period',[7,30],horizontal=True);cut=date.today()-timedelta(days=days-1);rows=[]
 for r in read(D):
  try:dt=datetime.strptime(r['date'],'%Y-%m-%d').date()
  except:continue
  if cut<=dt<=date.today() and dt.weekday()<5:rows.append(r)
 by=defaultdict(lambda:[0,0])
 for r in rows:by[r['item']][0]+=r['done']=='True';by[r['item']][1]+=1
 for k,(y,n) in by.items():pc=round(y/n*100);st.write(f'**{k}** {pc}%');st.progress(pc)
else:
 st.header('👨‍👩‍👦 Parent Dashboard')
 if not st.session_state.get('parent'):
  pin=st.text_input('Parent PIN',type='password')
  if st.button('Unlock',type='primary'):
   if pin==str(st.secrets.get('parent_pin','')):st.session_state.parent=True;st.rerun()
   else:st.error('Incorrect PIN')
  st.stop()
 if st.button('Lock'):st.session_state.parent=False;st.rerun()
 rows=read(D);st.write(f'Check-in records: **{len(rows)}**')
 by=defaultdict(dict)
 for r in rows:by[r['date']][r['item']]='Yes' if r['done']=='True' else 'No'
 for ds in sorted(by,reverse=True):
  with st.expander(ds):
   for k,v in by[ds].items():st.write(f'**{k}:** {v}')
