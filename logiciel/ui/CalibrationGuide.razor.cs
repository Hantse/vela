using System.Globalization;
using System.Net.Http.Json;
using Microsoft.AspNetCore.Components;

namespace Vela;

public partial class CalibrationGuide : IDisposable
{
    [Inject] private HttpClient Http { get; set; } = null!;
    [Parameter] public bool Online { get; set; }
    [Parameter] public bool Simulation { get; set; }
    [Parameter] public bool Scanning { get; set; }
    [Parameter] public bool NodeBusy { get; set; }
    [Parameter] public string NodeLabel { get; set; } = "";
    [Parameter] public EventCallback<ScanOptions> Changed { get; set; }

    public readonly record struct ScanOptions(bool CameraBusy, bool NodeBusy, bool Metric, double? ReferenceMm);
    readonly CancellationTokenSource lifetime = new();
    // rpicam-still can wait up to 30 s. Keep the 6 s timeout on status and stop commands.
    HttpClient? captureClient;
    ScanOptions previous;
    Calibration? data;
    bool open, metric, polling, failed;
    DateTime lastRead;
    long revision;
    string pending = "", confirm = "", error = "";
    string square = "16", reference = "140";

    bool Offline => !Online || failed || data is null || data.Simulation != Simulation;
    bool Capturing => data?.State == "capturing" || pending == "capture";
    bool Solving => data?.State is "queued" or "running" || pending == "solve";
    bool FixedFocus => data?.Focus is >= 0 and <= 32;
    bool Locked => Offline || Simulation || Scanning || Capturing || pending.Length > 0;
    bool CanCapture => !Locked && !Solving && FixedFocus && data!.Count < 24;
    bool CanSolve => !Locked && FixedFocus && !Solving && !NodeBusy && SquareMm.HasValue &&
                     data is { Enabled:true, Count: >= 12 and <= 24 };
    CameraProfile? Active => !Offline && !Simulation && FixedFocus &&
        data!.Profile is { Used: > 0, Rms: >= 0, Params.Length: 8 } p &&
        p.Width == data.Width && p.Height == data.Height ? p : null;

    static double? Measure(string value, double min, double max) =>
        double.TryParse(value.Trim().Replace(',', '.'), NumberStyles.AllowDecimalPoint,
                        CultureInfo.InvariantCulture, out var number) && number >= min && number <= max
                        ? number : null;
    static string French(double n) => n.ToString("0.###", CultureInfo.InvariantCulture).Replace('.', ',');
    double? SquareMm => Measure(square, 1, 100);
    double? ReferenceMm => metric && Active is not null ? Measure(reference, 130, 150) : null;

    string Summary => !Online ? "Hors ligne" : Simulation ? "Guide" :
        failed ? "Indisponible" : data is null ? "Connexion…" : Capturing ? "Prise en cours" :
        Solving ? "Calcul en cours" : data.State == "error" ? "Échec" :
        metric && ReferenceMm is null ? "Disque à vérifier" :
        Active is not null ? metric ? "Profil actif · mm" : "Profil actif" :
        data.Count > 0 ? $"{data.Count} / 24 photos" : "Aucun profil";

    async Task Notify()
    {
        var next = new ScanOptions(Capturing || pending.Length > 0, Solving, metric, ReferenceMm);
        if (previous == next || lifetime.IsCancellationRequested) return;
        previous = next;
        await Changed.InvokeAsync(next);
    }

    // Reuse the parent status clock. Avoid a second continuously running task.
    protected override async Task OnParametersSetAsync()
    {
        if (Simulation) metric = false;
        if (!Online)
        {
            lastRead = DateTime.MinValue;
            confirm = "";
        }
        else if (!polling && pending.Length == 0 &&
                 (data is not null && data.Simulation != Simulation ||
                  (DateTime.UtcNow - lastRead).TotalSeconds >= (Capturing || Solving ? 1 : open ? 4 : 15)))
            await Refresh();
        await Notify();
    }

    async Task Refresh()
    {
        long version = ++revision;
        polling = true;
        try
        {
            var next = await Http.GetFromJsonAsync("api/calibration", Api.Default.Calibration, lifetime.Token);
            if (version != revision) return;
            if (next is null || next.State is not ("idle" or "collecting" or "capturing" or "queued"
                or "running" or "completed" or "error")) throw new InvalidDataException();
            if (next.Id != data?.Id || next.Count != data.Count || next.State != data.State) confirm = "";
            data = next;
            failed = false;
        }
        catch (Exception)
        {
            if (version == revision) failed = true;
        }
        finally
        {
            if (version == revision) { polling = false; lastRead = DateTime.UtcNow; }
        }
        await Notify();
    }

    async Task Toggle()
    {
        open = !open;
        confirm = "";
        if (open && Online && pending.Length == 0 && !polling) await Refresh();
    }

    async Task Command(string name)
    {
        if (Locked || name switch {
            "capture" => !CanCapture, "solve" => !CanSolve,
            "reset" => data!.Count == 0 && !Solving && data.State != "error",
            "disable" => Active is null || Solving, _ => true }) return;
        if (name is "reset" or "disable" && confirm != name)
        {
            confirm = name;
            return;
        }
        confirm = error = "";
        pending = name;
        ++revision;
        polling = false;
        await Notify();
        var ct = lifetime.Token;
        try
        {
            using var request = new HttpRequestMessage(HttpMethod.Post, "api/calibration/" + name);
            request.Headers.Add("X-Scanner", "1");
            if (name == "solve")
                request.Content = JsonContent.Create(new SolveCalibration(SquareMm!.Value), Api.Default.SolveCalibration);
            var client = Http;
            if (name == "capture")
                client = captureClient ??= new HttpClient { BaseAddress = Http.BaseAddress, Timeout = TimeSpan.FromSeconds(38) };
            using var response = await client.SendAsync(request, ct);
            if (!response.IsSuccessStatusCode)
                error = (await response.Content.ReadFromJsonAsync(Api.Default.Failure, ct))?.Error
                        ?? "Commande refusée par le Pi.";
            else if (name == "disable") metric = false;
        }
        catch (Exception)
        {
            error = "Le Pi n’a pas confirmé la commande. Vérifie la série avant de réessayer.";
        }
        finally
        {
            if (!ct.IsCancellationRequested) await Refresh();
            pending = "";
            await Notify();
        }
    }

    public void Dispose()
    {
        lifetime.Cancel();
        captureClient?.Dispose();
        lifetime.Dispose();
    }
}
