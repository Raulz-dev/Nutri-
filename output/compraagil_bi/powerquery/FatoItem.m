// Nova Consulta em Branco. Nome: FatoItem. Requer consulta PastaDados.
let
    Fonte = Csv.Document(File.Contents(PastaDados & "FatoItem.csv"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    Cabecalhos = Table.PromoteHeaders(Fonte, [PromoteAllScalars=true]),
    Vazios = Table.ReplaceValue(Cabecalhos, "", null, Replacer.ReplaceValue, Table.ColumnNames(Cabecalhos)),
    Texto = Table.TransformColumnTypes(Vazios, List.Transform(Table.ColumnNames(Vazios), each {_, type text})),
    Tipos = Table.TransformColumnTypes(Texto, {{"DataCompra", type datetime}, {"price", type number}, {"freight_value", type number}, {"order_item_id", Int64.Type}, {"shipping_limit_date", type datetime}}, "en-US") ,
    Datas = Table.TransformColumns(Tipos, {{"DataCompra", Date.From, type date}})
in
    Datas
