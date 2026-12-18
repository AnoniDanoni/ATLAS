using System;
using System.IO;
using System.Reflection;
using System.Runtime.CompilerServices;
using System.Text;
using Autodesk.Navisworks.Api.Automation;

internal static class NavisworksBridge
{
    [STAThread]
    private static int Main(string[] args)
    {
        Console.OutputEncoding = new UTF8Encoding(false);
        Console.InputEncoding = new UTF8Encoding(false);
        if (args.Length != 3)
        {
            Console.WriteLine("ERRO Expected paths for Automation, the plug-in, and its output.");
            return 1;
        }

        string automationDll = args[0];
        AppDomain.CurrentDomain.AssemblyResolve += (sender, request) =>
            new AssemblyName(request.Name).Name == "Autodesk.Navisworks.Automation"
                ? Assembly.LoadFrom(automationDll)
                : null;

        try
        {
            OpenModels(args[1], args[2], Path.Combine(Path.GetDirectoryName(automationDll), "Roamer.exe"));
            return 0;
        }
        catch (Exception error)
        {
            WriteError(error);
            return 1;
        }
    }

    private static void WriteError(Exception error)
    {
        string message = error.GetBaseException().Message.Replace('\r', ' ').Replace('\n', ' ');
        Console.WriteLine("ERRO " + message);
    }

    // Resolve a DLL da Autodesk depois de registrar o local da instalação.
    [MethodImpl(MethodImplOptions.NoInlining)]
    private static void OpenModels(string pluginPath, string outputPath, string executable)
    {
        using (var navisworks = new NavisworksApplication())
        {
            navisworks.Visible = true;
            navisworks.AddPluginAssembly(pluginPath);
            if (navisworks.ExecuteAddInPlugin("AtlasVerifyNavisworks.ATLS", executable) != 0)
                throw new InvalidOperationException("A instância aberta não corresponde ao Navisworks selecionado.");

            bool modelOpened = false;
            string line;
            while ((line = Console.ReadLine()) != null)
            {
                var command = line.Split('\t');
                try
                {
                    if (command.Length == 2 && command[0] == "OPEN")
                    {
                        navisworks.OpenFile(command[1]);
                        if (!modelOpened)
                        {
                            navisworks.StayOpen();
                            modelOpened = true;
                        }

                        if (navisworks.ExecuteAddInPlugin("AtlasSelectionTree.ATLS", outputPath) != 0)
                            throw new InvalidOperationException("Não foi possível ler a Selection Tree do modelo.");
                    }
                    else if (command.Length == 2 && command[0] == "SAVE_NWF" && modelOpened)
                    {
                        if (navisworks.ExecuteAddInPlugin("AtlasSaveNwf.ATLS", command[1]) != 0)
                            throw new InvalidOperationException("Não foi possível salvar o NWF.");
                    }
                    else if (command.Length == 2 && command[0] == "OPEN_GENERAL" && modelOpened)
                    {
                        navisworks.OpenFile(command[1]);
                    }
                    else if (command.Length == 2 && command[0] == "HIDE_IMPORT_SYMBOLS" && modelOpened)
                    {
                        if (navisworks.ExecuteAddInPlugin("AtlasHideImportSymbols.ATLS", command[1]) != 0)
                            throw new InvalidOperationException("Não foi possível ocultar os símbolos de importação DWG.");
                    }
                    else if (command.Length == 2 && command[0] == "SAVE_GENERAL" && modelOpened)
                    {
                        if (navisworks.ExecuteAddInPlugin("AtlasSaveGeneralNwf.ATLS", command[1]) != 0)
                            throw new InvalidOperationException("Não foi possível salvar o NWF geral.");
                    }
                    else if (command.Length == 3 && command[0] == "PUBLISH" && modelOpened)
                    {
                        if (navisworks.ExecuteAddInPlugin("AtlasPublishNwd.ATLS", command[1], command[2]) != 0)
                            throw new InvalidOperationException("Não foi possível publicar o NWD.");
                    }
                    else
                    {
                        throw new InvalidOperationException("Comando inválido para a sessão do Navisworks.");
                    }
                    Console.WriteLine("OK");
                }
                catch (Exception error)
                {
                    WriteError(error);
                }
            }
        }
    }
}
