using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Text;
using Autodesk.Navisworks.Api;
using Autodesk.Navisworks.Api.Plugins;

[Plugin("AtlasVerifyNavisworks", "ATLS")]
public sealed class NavisworksVerifyInstallation : AddInPlugin
{
    public override int Execute(params string[] parameters)
    {
        if (parameters.Length != 1)
            return 1;

        using (var process = Process.GetCurrentProcess())
        {
            return string.Equals(process.MainModule.FileName, parameters[0], StringComparison.OrdinalIgnoreCase) ? 0 : 1;
        }
    }
}

[Plugin("AtlasSelectionTree", "ATLS")]
public sealed class NavisworksSelectionTree : AddInPlugin
{
    private static readonly char[] PathSeparators = { '\\', '/' };

    public override int Execute(params string[] parameters)
    {
        var document = Application.ActiveDocument;
        if (parameters.Length != 1 || document == null)
            return 1;

        var names = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        foreach (Model model in document.Models)
        {
            AddNwcName(names, model.FileName);
            AddNwcName(names, model.RootItem.DisplayName);
        }

        File.WriteAllLines(parameters[0], names, new UTF8Encoding(false));
        return 0;
    }

    private static void AddNwcName(HashSet<string> names, string path)
    {
        if (!string.IsNullOrEmpty(path) && path.EndsWith(".nwc", StringComparison.OrdinalIgnoreCase))
            names.Add(path.Substring(path.LastIndexOfAny(PathSeparators) + 1));
    }
}

internal static class NavisworksActiveNwf
{
    internal static Document Require(string expectedPath)
    {
        var document = Application.ActiveDocument;
        if (document == null || string.IsNullOrEmpty(document.CurrentFileName) ||
            !string.Equals(Path.GetFullPath(document.CurrentFileName), Path.GetFullPath(expectedPath), StringComparison.OrdinalIgnoreCase))
            throw new InvalidOperationException("O NWF da área já não está ativo no Navisworks.");
        return document;
    }
}

[Plugin("AtlasSaveNwf", "ATLS")]
public sealed class NavisworksSaveNwf : AddInPlugin
{
    public override int Execute(params string[] parameters)
    {
        if (parameters.Length != 1 || !string.Equals(Path.GetExtension(parameters[0]), ".nwf", StringComparison.OrdinalIgnoreCase))
            throw new ArgumentException("Informe o NWF ativo para salvar.");

        var document = NavisworksActiveNwf.Require(parameters[0]);
        NavisworksHideImportSymbols.HideDwg(document);
        document.SaveFile(document.CurrentFileName);
        return 0;
    }
}

[Plugin("AtlasHideImportSymbols", "ATLS")]
public sealed class NavisworksHideImportSymbols : AddInPlugin
{
    public override int Execute(params string[] parameters)
    {
        if (parameters.Length != 1 || !string.Equals(Path.GetExtension(parameters[0]), ".nwf", StringComparison.OrdinalIgnoreCase))
            throw new ArgumentException("Informe o NWF ativo para ocultar os símbolos de importação.");

        HideDwg(NavisworksActiveNwf.Require(parameters[0]));
        return 0;
    }

    internal static void HideDwg(Document document)
    {
        var symbols = document.Models.RootItems
            .SelectMany(root => root.DescendantsAndSelf)
            .Where(item => !item.IsHidden && IsImportSymbol(item) && item.Children.Any(IsDwg))
            .ToList();
        if (symbols.Count > 0)
            document.Models.SetHidden(symbols, true);
    }

    private static bool IsImportSymbol(ModelItem item)
    {
        return IsImportSymbolName(item.DisplayName) || IsImportSymbolName(item.ClassDisplayName);
    }

    private static bool IsImportSymbolName(string name)
    {
        var label = name == null ? null : name.Trim();
        return string.Equals(label, "Símbolo de importação", StringComparison.OrdinalIgnoreCase) ||
            string.Equals(label, "Import Symbol", StringComparison.OrdinalIgnoreCase);
    }

    private static bool IsDwg(ModelItem item)
    {
        return HasDwgExtension(item.DisplayName) ||
            string.Equals(item.ClassDisplayName, "DWG", StringComparison.OrdinalIgnoreCase) ||
            HasDwgFileProperty(item, DataPropertyNames.ItemFileName) ||
            HasDwgFileProperty(item, DataPropertyNames.ItemSourceFileName);
    }

    private static bool HasDwgFileProperty(ModelItem item, string propertyName)
    {
        var property = item.PropertyCategories.FindPropertyByName(PropertyCategoryNames.Item, propertyName);
        if (property == null)
            return false;

        var value = property.Value;
        return (value.IsDisplayString && HasDwgExtension(value.ToDisplayString())) ||
            (value.IsIdentifierString && HasDwgExtension(value.ToIdentifierString()));
    }

    private static bool HasDwgExtension(string name)
    {
        return !string.IsNullOrEmpty(name) && name.TrimEnd().EndsWith(".dwg", StringComparison.OrdinalIgnoreCase);
    }
}

[Plugin("AtlasSaveGeneralNwf", "ATLS")]
public sealed class NavisworksSaveGeneralNwf : AddInPlugin
{
    public override int Execute(params string[] parameters)
    {
        if (parameters.Length != 1 || !string.Equals(Path.GetExtension(parameters[0]), ".nwf", StringComparison.OrdinalIgnoreCase))
            throw new ArgumentException("Informe o NWF geral para salvar.");

        var document = NavisworksActiveNwf.Require(parameters[0]);
        document.SaveFile(document.CurrentFileName);
        return 0;
    }
}

[Plugin("AtlasPublishNwd", "ATLS")]
public sealed class NavisworksPublishNwd : AddInPlugin
{
    public override int Execute(params string[] parameters)
    {
        if (parameters.Length != 2 || !string.Equals(Path.GetExtension(parameters[1]), ".nwd", StringComparison.OrdinalIgnoreCase))
            throw new ArgumentException("Informe um destino com extensão .nwd.");

        var document = NavisworksActiveNwf.Require(parameters[0]);
        using (var properties = new PublishProperties())
        {
            properties.AllowResave = true;
            properties.DisplayOnOpen = false;
            properties.DisplayAtPassword = false;
            properties.EmbedDatabaseProperties = false;
            properties.RemoveExpiryDate();
            properties.RemovePassword();
#if NWD_EXPORT_OPTIONS
            using (var options = new NwdExportOptions())
            {
                var fileVersionType = typeof(DocumentFileVersion);
                var latestFormat = Enum.GetNames(fileVersionType)
                    .Where(name => name.StartsWith("Navisworks", StringComparison.Ordinal))
                    .Max(name => (int)(DocumentFileVersion)Enum.Parse(fileVersionType, name));
                options.FileVersion = latestFormat;
                options.ExcludeHiddenItems = false;
                options.EmbedXrefs = false;
                options.PreventObjectPropertyExport = false;
                document.PublishFile(parameters[1], options, properties);
            }
#else
            properties.EmbedTextures = false;
            properties.PreventObjectPropertyExport = false;
            document.PublishFile(parameters[1], properties);
#endif
        }

        return 0;
    }
}
