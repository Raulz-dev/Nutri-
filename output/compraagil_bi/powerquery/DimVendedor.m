// Nova Consulta em Branco. Nome: DimVendedor. Requer consulta PastaDados.
let
    Fonte = Csv.Document(File.Contents(PastaDados & "DimVendedor.csv"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    Cabecalhos = Table.PromoteHeaders(Fonte, [PromoteAllScalars=true]),
    Vazios = Table.ReplaceValue(Cabecalhos, "", null, Replacer.ReplaceValue, Table.ColumnNames(Cabecalhos)),
    Texto = Table.TransformColumnTypes(Vazios, List.Transform(Table.ColumnNames(Vazios), each {_, type text})),
    Tipos = Table.TransformColumnTypes(Texto, {}, "en-US")
in
    Tipos
