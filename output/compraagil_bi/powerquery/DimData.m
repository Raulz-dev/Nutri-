// Nova Consulta em Branco. Nome: DimData. Requer consulta PastaDados.
let
    Fonte = Csv.Document(File.Contents(PastaDados & "DimData.csv"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    Cabecalhos = Table.PromoteHeaders(Fonte, [PromoteAllScalars=true]),
    Vazios = Table.ReplaceValue(Cabecalhos, "", null, Replacer.ReplaceValue, Table.ColumnNames(Cabecalhos)),
    Texto = Table.TransformColumnTypes(Vazios, List.Transform(Table.ColumnNames(Vazios), each {_, type text})),
    Tipos = Table.TransformColumnTypes(Texto, {{"Data", type datetime}, {"Ano", Int64.Type}, {"Mes", Int64.Type}}, "en-US") ,
    Datas = Table.TransformColumns(Tipos, {{"Data", Date.From, type date}})
in
    Datas
