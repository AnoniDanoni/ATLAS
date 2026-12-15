using System;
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
            OpenModels(args[1], args[2]);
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
    private static void OpenModels(string pluginPath, string outputPath)
    {
        using (var navisworks = new NavisworksApplication())
        {
            navisworks.Visible = true;
            bool pluginLoaded = false;
            string line;
            while ((line = Console.ReadLine()) != null)
            {
                var command = line.Split('\t');
                try
                {
                    if (command.Length == 2 && command[0] == "OPEN")
                    {
                        navisworks.OpenFile(command[1]);
                        if (!pluginLoaded)
                        {
                            navisworks.StayOpen();
                            navisworks.AddPluginAssembly(pluginPath);
                            pluginLoaded = true;
                        }

                        if (navisworks.ExecuteAddInPlugin("AtlasSelectionTree.ATLS", outputPath) != 0)
                            throw new InvalidOperationException("Não foi possível ler a Selection Tree do modelo.");
                    }
                    else if (command.Length == 2 && command[0] == "SAVE_NWF" && pluginLoaded)
                    {
                        if (navisworks.ExecuteAddInPlugin("AtlasSaveNwf.ATLS", command[1]) != 0)
                            throw new InvalidOperationException("Não foi possível salvar o NWF.");
                    }
                    else if (command.Length == 3 && command[0] == "PUBLISH" && pluginLoaded)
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
