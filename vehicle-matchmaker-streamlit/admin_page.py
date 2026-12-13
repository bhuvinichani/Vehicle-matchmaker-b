"""No-code vehicle catalogue management UI."""
import os, json, re
import streamlit as st
import database
from matcher import CATEGORY_ORDER, FUEL_OPTIONS


def render_admin(vehicles):
    st.markdown('<div class="section-title">Admin dashboard</div><div class="section-sub">Manage website vehicle data without editing Python files. Changes are saved in SQLite.</div>', unsafe_allow_html=True)
    password = os.getenv('VM_ADMIN_PASSWORD')
    if password:
        entered = st.text_input('Admin password', type='password', key='admin_password')
        if entered != password:
            st.info('Enter the admin password to manage the catalogue.')
            return
    tabs=st.tabs(['Add vehicle','Edit / delete','Import / export'])
    with tabs[0]:
        with st.form('add_vehicle'):
            a,b,c=st.columns(3)
            make=a.text_input('Brand / make*'); model=b.text_input('Model name*'); category=c.selectbox('Category*',CATEGORY_ORDER)
            d,e,f=st.columns(3)
            pmin=d.number_input('Starting price (₹)*',min_value=0,value=500000,step=10000)
            pmax=e.number_input('Top price (₹)*',min_value=0,value=800000,step=10000)
            seats=f.number_input('Seats*',min_value=1,max_value=60,value=5)
            fuels=st.multiselect('Fuel options*',['Petrol','Diesel','CNG','Electric','Hybrid','Non-motorized'],default=['Petrol'])
            transmissions=st.multiselect('Transmission*',['Manual','Automatic','Automatic (AMT)','CVT','DCT','Single-speed','None'],default=['Manual'])
            g,h,i=st.columns(3)
            mileage=g.text_input('Mileage / range','Not verified'); kmpl=h.number_input('Claimed km/l (0 = unknown)',min_value=0.0,value=0.0,step=0.5); generation=i.text_input('Generation / version','Not specified')
            j,k=st.columns(2)
            engine=j.text_input('Engine / battery details'); source=k.text_input('Data source','Added by admin')
            source_url=st.text_input('Source URL (optional)'); use=st.multiselect('Suitable usage',['City commute','Family trips','Highway','Daily long commute','Rural roads','Business','Goods transport','Short errands'])
            submitted=st.form_submit_button('Save vehicle to website',type='primary')
            if submitted:
                if not make.strip() or not model.strip() or not fuels or not transmissions:
                    st.error('Please complete all required fields.')
                else:
                    vid=re.sub(r'[^a-z0-9]+','-',f'{make}-{model}'.lower()).strip('-')
                    rec=dict(id=vid,make=make.strip(),model=model.strip(),category=category,generation=generation,price_min=int(pmin),price_max=int(pmax),price_status='indicative',fuels=fuels,transmissions=transmissions,seats=int(seats),mileage=None if mileage.strip().lower()=='not verified' else mileage.strip(),kmpl=kmpl or None,range_km=None,engine=engine or None,power=None,power_ps=None,ground_mm=None,boot_l=None,safety=None,compact=False,use=use,source=source,source_url=source_url or None,checked='Updated by admin',image=None,art='suv' if category=='SUV' else 'hatch',color='#64748b')
                    try:
                        database.save_vehicle(rec); st.success(f'{make} {model} saved. It will appear in Browse and recommendations after refresh.'); st.rerun()
                    except Exception as ex: st.error(str(ex))
    with tabs[1]:
        if not vehicles: st.info('No vehicles found.')
        else:
            options={f"{v['make']} {v['model']} ({v['id']})":v['id'] for v in vehicles}
            selected=st.selectbox('Choose a vehicle to edit or delete',list(options))
            v=next(x for x in vehicles if x['id']==options[selected])
            with st.form('edit_vehicle'):
                x,y,z=st.columns(3)
                make=x.text_input('Make',v['make']); model=y.text_input('Model',v['model']); category=z.selectbox('Category',CATEGORY_ORDER,index=CATEGORY_ORDER.index(v['category']) if v['category'] in CATEGORY_ORDER else 0)
                x,y,z=st.columns(3)
                pmin=x.number_input('Starting price (₹)',min_value=0,value=int(v['price_min']),step=10000); pmax=y.number_input('Top price (₹)',min_value=0,value=int(v['price_max']),step=10000); seats=z.number_input('Seats',min_value=1,max_value=60,value=int(v['seats']))
                fuels=st.multiselect('Fuel options',['Petrol','Diesel','CNG','Electric','Hybrid','Non-motorized'],default=v.get('fuels',[])); trans=st.multiselect('Transmission options',['Manual','Automatic','Automatic (AMT)','CVT','DCT','Single-speed','None'],default=v.get('transmissions',[]))
                mileage=st.text_input('Mileage / range',v.get('mileage') or ''); kmpl=st.number_input('Claimed km/l (0 = unknown)',min_value=0.0,value=float(v.get('kmpl') or 0),step=.5)
                engine=st.text_input('Engine / battery',v.get('engine') or ''); source=st.text_input('Data source',v.get('source') or ''); url=st.text_input('Source URL',v.get('source_url') or '')
                save=st.form_submit_button('Update vehicle',type='primary')
                if save:
                    v.update(make=make,model=model,category=category,price_min=int(pmin),price_max=int(pmax),seats=int(seats),fuels=fuels,transmissions=trans,mileage=mileage or None,kmpl=kmpl or None,engine=engine or None,source=source,source_url=url or None,price_status='indicative' if v.get('price_status') not in ['listed','approximate'] else v['price_status'],checked='Updated by admin')
                    try: database.save_vehicle(v); st.success('Vehicle updated.'); st.rerun()
                    except Exception as ex: st.error(str(ex))
            with st.popover('Delete this vehicle'):
                st.warning(f"Permanently delete {v['make']} {v['model']} from the catalogue?")
                if st.button('Confirm delete',key='confirm_delete',type='primary'):
                    database.delete_vehicle(v['id']); st.success('Vehicle deleted.'); st.rerun()
    with tabs[2]:
        st.download_button('Download catalogue JSON',database.export_json(),file_name='vehicle_catalogue.json',mime='application/json')
        uploaded=st.file_uploader('Import vehicle catalogue JSON',type=['json'])
        if uploaded and st.button('Import / update records'):
            try:
                database.import_json(json.loads(uploaded.getvalue().decode('utf-8'))); st.success('Import complete. Refresh the page to see updates.'); st.rerun()
            except Exception as ex: st.error(f'Import failed: {ex}')
