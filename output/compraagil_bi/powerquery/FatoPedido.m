// Nova Consulta em Branco. Nome: FatoPedido. Requer consulta PastaDados.
let
    Fonte = Csv.Document(File.Contents(PastaDados & "FatoPedido.csv"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    Cabecalhos = Table.PromoteHeaders(Fonte, [PromoteAllScalars=true]),
    Vazios = Table.ReplaceValue(Cabecalhos, "", null, Replacer.ReplaceValue, Table.ColumnNames(Cabecalhos)),
    Texto = Table.TransformColumnTypes(Vazios, List.Transform(Table.ColumnNames(Vazios), each {_, type text})),
    Tipos = Table.TransformColumnTypes(Texto, {{"DataCompra", type datetime}, {"ElegivelPrazo", type logical}, {"Atrasado", type logical}, {"Nota", Int64.Type}, {"DiasEntrega", type number}, {"DiasAtraso", type number}, {"order_purchase_timestamp", type datetime}, {"order_approved_at", type datetime}, {"order_delivered_carrier_date", type datetime}, {"order_delivered_customer_date", type datetime}, {"order_estimated_delivery_date", type datetime}}, "en-US") ,
    Datas = Table.TransformColumns(Tipos, {{"DataCompra", Date.From, type date}})
in
    Datas
