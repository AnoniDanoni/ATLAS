using System;
using System.Collections.Generic;
using System.IO;
using System.Text;
using Autodesk.Navisworks.Api;
using Autodesk.Navisworks.Api.Plugins;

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
            properties.EmbedTextures = false;
            properties.PreventObjectPropertyExport = false;
            properties.RemoveExpiryDate();
            properties.RemovePassword();
            document.PublishFile(parameters[1], properties);
        }

        return 0;
    }
}
