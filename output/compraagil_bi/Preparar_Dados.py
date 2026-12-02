from pathlib import Path
import pandas as pd, json
import argparse
parser=argparse.ArgumentParser(description='Prepara os CSVs Olist para o BI CompraAgil')
parser.add_argument('--origem', type=Path, required=True)
parser.add_argument('--saida', type=Path, default=Path(__file__).resolve().parent)
args=parser.parse_args()
src=args.origem;out=args.saida; data=out/'dados';data.mkdir(parents=True, exist_ok=True)
def read(n):return pd.read_csv(src/f'olist_{n}_dataset.csv')
o=read('orders');i=read('order_items');c=read('customers');p=read('products');s=read('sellers');r=read('order_reviews')
assert o.order_id.is_unique and c.customer_id.is_unique and p.product_id.is_unique and s.seller_id.is_unique
assert not i.duplicated(['order_id','order_item_id']).any()
assert i.order_id.isin(o.order_id).all() and i.product_id.isin(p.product_id).all() and i.seller_id.isin(s.seller_id).all()
assert o.customer_id.isin(c.customer_id).all()
for k in [x for x in o.columns if x.endswith('_at') or x.endswith('_timestamp') or x.endswith('_date')]:o[k]=pd.to_datetime(o[k],errors='raise')
for k in ['review_creation_date','review_answer_timestamp']:r[k]=pd.to_datetime(r[k],errors='raise')
r=r.sort_values(['order_id','review_answer_timestamp','review_creation_date','review_id'],na_position='first').drop_duplicates('order_id',keep='last')
assert r.order_id.is_unique
f=o.merge(r[['order_id','review_score']],on='order_id',how='left',validate='1:1').rename(columns={'review_score':'Nota'})
f['DataCompra']=f.order_purchase_timestamp.dt.normalize()
f['ElegivelPrazo']=(f.order_status.eq('delivered')&f.order_delivered_customer_date.notna()&f.order_estimated_delivery_date.notna()&f.order_delivered_customer_date.ge(f.order_purchase_timestamp))
f['Atrasado']=(f.ElegivelPrazo & f.order_delivered_customer_date.dt.normalize().gt(f.order_estimated_delivery_date.dt.normalize()))
f['SituacaoPrazo']='Sem classificação';f.loc[f.ElegivelPrazo,'SituacaoPrazo']='No prazo';f.loc[f.Atrasado,'SituacaoPrazo']='Atrasado'
f['DiasEntrega']=((f.order_delivered_customer_date-f.order_purchase_timestamp).dt.total_seconds()/86400).where(f.ElegivelPrazo)
f['DiasAtraso']=(f.order_delivered_customer_date.dt.normalize()-f.order_estimated_delivery_date.dt.normalize()).dt.days.clip(lower=0).where(f.ElegivelPrazo)
f['Nota']=f.Nota.where(f.Nota.between(1,5))
f['Nota']=f.Nota.astype('Int64')
i=i.merge(f[['order_id','DataCompra']],on='order_id',validate='m:1')
p=p.fillna({'product_category_name':'Não informado'})
cal=pd.DataFrame({'Data':pd.date_range(f.DataCompra.min(),f.DataCompra.max())});cal['Ano']=cal.Data.dt.year;cal['Mes']=cal.Data.dt.month;cal['AnoMes']=cal.Data.dt.strftime('%Y-%m');cal['Trimestre']='T'+cal.Data.dt.quarter.astype(str)
tables={'FatoPedido':f,'FatoItem':i,'DimCliente':c,'DimProduto':p,'DimVendedor':s,'DimData':cal}
for name,d in tables.items():d.to_csv(data/f'{name}.csv',index=False,date_format='%Y-%m-%d %H:%M:%S')
values=i.groupby('order_id').price.sum()
a=f.merge(c[['customer_id','customer_state']],on='customer_id',validate='m:1').merge(values.rename('ValorMercadorias'),on='order_id',how='left',validate='1:1')
q=a[a.DataCompra.between('2018-04-01','2018-06-30')].copy(); qd=q[q.order_status.eq('delivered')];qe=q[q.ElegivelPrazo]
prev=a[a.DataCompra.between('2018-01-01','2018-03-31')]
def metrics(d):
 de=d[d.order_status.eq('delivered')];e=d[d.ElegivelPrazo];rv=de.Nota.dropna();v=float(de.ValorMercadorias.sum())
 return {'pedidos_total':len(d),'entregues':len(de),'vendas':round(v,2),'ticket':round(v/len(de),2),'elegiveis':len(e),'atrasados':int(e.Atrasado.sum()),'no_prazo':float((~e.Atrasado).mean()),'valor_atrasado':round(float(e.loc[e.Atrasado,'ValorMercadorias'].sum()),2),'nota':float(rv.mean()),'avaliados':len(rv),'nota_baixa':float(rv.le(2).mean())}
uf=qe.groupby('customer_state').agg(elegiveis=('order_id','size'),atrasados=('Atrasado','sum'));uf['taxa']=uf.atrasados/uf.elegiveis
monthly=a[a.DataCompra.between('2017-09-01','2018-08-31')].groupby(a.DataCompra.dt.strftime('%Y-%m')).apply(lambda d:pd.Series(metrics(d)),include_groups=False)
reviews=qe.groupby('SituacaoPrazo').agg(nota=('Nota','mean'),avaliados=('Nota','count'),pedidos=('order_id','size'))
qa={'contagens':{k:len(v) for k,v in tables.items()},'reviews_excedentes':99224-len(r),'entregues_sem_prazo_valido':int((a.order_status.eq('delivered')&~a.ElegivelPrazo).sum()),'pedidos_sem_itens':int(a.ValorMercadorias.isna().sum()),'entregues_sem_itens':int((a.order_status.eq('delivered')&a.ValorMercadorias.isna()).sum()),'orfaos_review':int((~r.order_id.isin(o.order_id)).sum())}
assert qa['entregues_sem_itens']==0
assert qe.order_id.nunique()==len(qe)
assert abs(qd.ValorMercadorias.sum()-i[i.order_id.isin(qd.order_id)].price.sum())<0.01
assert qe.Atrasado.sum()+(~qe.Atrasado).sum()==len(qe)
detail=i.merge(q[['order_id','order_status','ElegivelPrazo','Atrasado']],on='order_id',validate='m:1').merge(p[['product_id','product_category_name']],on='product_id',validate='m:1')
groups={}
for key in ['product_category_name','seller_id']:
 ds=detail[detail.ElegivelPrazo]
 unique=ds.drop_duplicates([key,'order_id'])
 g=unique.groupby(key).agg(elegiveis=('order_id','size'),atrasados=('Atrasado','sum'))
 g['taxa']=g.atrasados/g.elegiveis
 g['valor_atrasado']=ds[ds.Atrasado].groupby(key).price.sum().reindex(g.index,fill_value=0)
 groups[key]=g.reset_index().to_dict('records')
result={'grupos':groups,'periodo':'01/04/2018 a 30/06/2018','q2':metrics(q),'q1':metrics(prev),'total':metrics(a),'qualidade':qa,'uf':uf.reset_index().to_dict('records'),'mensal':monthly.reset_index().rename(columns={'DataCompra':'mes'}).to_dict('records'),'avaliacoes':reviews.reset_index().to_dict('records')}
(out/'Resultados_Validados.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in result.items() if k not in ['uf','mensal','grupos']},ensure_ascii=False,indent=2))
print('UFs',uf.sort_values('taxa',ascending=False).head(8).to_string())
