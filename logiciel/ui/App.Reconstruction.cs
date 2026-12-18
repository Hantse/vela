using System.Net.Http.Json;

namespace Vela;

public partial class App
{
    Reconstruction? node;
    bool nodeFailed, nodeSending, nodePolling;
    long nodeRevision;
    DateTime lastNode;
    string nodeError = "";

    bool Reconstructing => node?.State is "queued" or "running";
    string NodeLabel => !online || nodeFailed ? "indisponible" : node switch
    {
        null => "connexion…",
        { Enabled: false } => "non configurée",
        { Online: true } => "PC connecté",
        _ => "PC hors ligne"
    };

    static string JobName(Reconstruction job) => job.State switch
    {
        "queued" => "Reconstruction en attente",
        "running" => $"Reconstruction · {job.Progress} %",
        "completed" => "Maillage disponible",
        "cancelled" => "Reconstruction annulée",
        _ => "Échec de la reconstruction"
    };

    string JobDate(string id) => history.FirstOrDefault(e => e.Id == id) is { } scan
        ? DateTimeOffset.FromUnixTimeSeconds(scan.StartedAt).ToLocalTime().ToString("dd/MM · HH:mm")
        : id;

    void SetJob(Reconstruction? next)
    {
        if (next is null) throw new InvalidDataException();
        if ((next.State != node?.State || next.ScanId != node?.ScanId) &&
            next.State is "completed" or "error" or "cancelled") lastHistory = DateTime.MinValue;
        node = next;
        nodeFailed = false;
    }

    async Task RefreshNode(CancellationToken ct)
    {
        long version = nodeRevision;
        nodePolling = true;
        try
        {
            var next = await Http.GetFromJsonAsync("api/reconstruction", Api.Default.Reconstruction, ct);
            if (version == nodeRevision) SetJob(next);
        }
        catch (Exception)
        {
            if (version == nodeRevision) nodeFailed = true;
        }
        finally { nodePolling = false; }
        if (!ct.IsCancellationRequested) StateHasChanged();
    }

    async Task CommandNode(string id, bool cancel)
    {
        if (nodeSending || !online || node?.Enabled != true || cancel != Reconstructing) return;
        ++nodeRevision;
        nodeSending = true;
        nodeError = "";
        var ct = lifetime.Token;
        try
        {
            var url = "api/reconstruction/" + Uri.EscapeDataString(id) + (cancel ? "/cancel" : "");
            using var request = new HttpRequestMessage(HttpMethod.Post, url);
            request.Headers.Add("X-Scanner", "1");
            using var response = await Http.SendAsync(request, ct);
            if (response.IsSuccessStatusCode)
                SetJob(await response.Content.ReadFromJsonAsync(Api.Default.Reconstruction, ct));
            else
                nodeError = (await response.Content.ReadFromJsonAsync(Api.Default.Failure, ct))?.Error
                    ?? "Le Pi a refusé la commande.";
        }
        catch (Exception)
        {
            nodeError = "Le Pi n’a pas confirmé la commande de reconstruction.";
        }
        finally
        {
            lastNode = DateTime.MinValue;
            nodeSending = false;
        }
    }
}
