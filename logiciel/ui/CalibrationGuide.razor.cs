using System.Globalization;
using System.Net.Http.Json;
using Microsoft.AspNetCore.Components;

namespace Vela;

public partial class CalibrationGuide : IDisposable
{
    [Inject] private HttpClient Http { get; set; } = null!;
    [Parameter] public bool Visible { get; set; }
    [Parameter] public Reconstruction? Job { get; set; }
    [Parameter] public bool Online { get; set; }
    [Parameter] public bool CameraAvailable { get; set; }
    [Parameter] public bool MotorsAvailable { get; set; }
    [Parameter] public bool Scanning { get; set; }
    [Parameter] public bool NodeBusy { get; set; }
    [Parameter] public string NodeLabel { get; set; } = "";
    [Parameter] public EventCallback<ScanOptions> Changed { get; set; }
    [Parameter] public bool CanPrepareCube { get; set; }
    [Parameter] public EventCallback PrepareCube { get; set; }

    public readonly record struct ScanOptions(bool CameraBusy, bool NodeBusy, bool Metric, double? ReferenceMm);
    readonly CancellationTokenSource lifetime = new();
    // rpicam-still can wait up to 30 s. Keep the 6 s timeout on status and stop commands.
    HttpClient? captureClient;
    ScanOptions previous;
    Calibration? data;
    bool wasVisible, metric, polling, failed;
    DateTime lastRead;
    long revision;
    string pending = "", confirm = "", error = "";
    string square = "16", reference = "140", lensPosition = "";

    bool Offline => !Online || failed || data is null;
    bool Capturing => data?.State == "capturing" || pending == "capture";
    bool Automatic => data is { Automatic: true } or { State: "auto" or "localSolve" };
    bool Solving => data?.State is "queued" or "running" || pending == "solve";
    bool Completed => data?.State == "completed";
    bool ManualSeries => data is { LocalSeries: false, Id.Length: > 0 };
    bool HasSeries => ManualSeries || data is { LocalSeries: true } or { State: "error" or "paused" };
    bool CameraReady => !Offline && CameraAvailable && data!.CameraAvailable;
    bool LocalAvailable => CameraReady && data!.Local;
    int Target => ManualSeries ? 24 : Math.Clamp(data?.Target ?? 12, 12, 24);
    string AutoLabel => pending == "auto" ? "Démarrage…" :
        data?.Count == 24 ? "Relancer le calcul" :
        data is { LocalSeries: true } or { State: "paused" } ? "Reprendre la calibration" : "Lancer la calibration automatique";
    int? Progress => !Offline && data!.State == "running" &&
        Job is { Kind: "calibration", State: "running" } job && job.ScanId == data.Id
        ? Math.Clamp(job.Progress, 0, 100) : null;
    bool FixedFocus => data?.Focus is >= 0 and <= 32;
    bool Locked => !CameraReady || Scanning || Capturing || Automatic || pending.Length > 0;
    bool CanSetFocus => LocalAvailable && !ManualSeries && data is { FixedByConfig: false, Count: 0 };
    bool InvalidFocus => CanSetFocus && lensPosition.Trim().Length > 0 && LensPosition is null;
    bool CanAuto => !Locked && !Solving && LocalAvailable &&
                    !ManualSeries && !Completed && SquareMm.HasValue && !InvalidFocus;
    bool CanPause => !Offline && Automatic && pending.Length == 0;
    bool CanReset => !Locked && (HasSeries || Solving);
    bool CanManual => CameraReady && !data!.LocalSeries && !Automatic;
    bool CanCapture => CanManual && !Locked && !Solving && data is { FixedByConfig: true, Count: < 24 };
    bool CanSolve => CanManual && !Locked && data!.FixedByConfig && !Solving && !NodeBusy && SquareMm.HasValue &&
                     data is { Enabled:true, Count: >= 12 and <= 24 };
    CameraProfile? Active => !Offline &&
        data!.Profile is { Used: > 0, Rms: >= 0, Params.Length: 8 } p &&
        p.Width == data.Width && p.Height == data.Height ? p : null;

    static double? Measure(string value, double min, double max) =>
        double.TryParse(value.Trim().Replace(',', '.'), NumberStyles.AllowDecimalPoint,
                        CultureInfo.InvariantCulture, out var number) && number >= min && number <= max
                        ? number : null;
    static string French(double n) => n.ToString("0.###", CultureInfo.InvariantCulture).Replace('.', ',');
    double? SquareMm => data is { LocalSeries: true, SquareMm: double mm } ? mm : Measure(square, 1, 100);
    double? LensPosition => CanSetFocus ? Measure(lensPosition, 0, 32) : null;
    double? ReferenceMm => CameraReady && MotorsAvailable && metric && Active is not null ? Measure(reference, 130, 150) : null;

    async Task Notify()
    {
        var next = new ScanOptions(Automatic || Capturing || pending.Length > 0, Solving, metric, ReferenceMm);
        if (previous == next || lifetime.IsCancellationRequested) return;
        previous = next;
        await Changed.InvokeAsync(next);
    }

    // Reuse the parent status clock. Avoid a second continuously running task.
    protected override async Task OnParametersSetAsync()
    {
        if (Visible != wasVisible)
        {
            wasVisible = Visible;
            confirm = "";
            if (Visible) lastRead = DateTime.MinValue;
        }
        if (!CameraAvailable || !MotorsAvailable) metric = false;
        if (!Online)
        {
            lastRead = DateTime.MinValue;
            confirm = "";
        }
        else if (!polling && pending.Length == 0 &&
                 (data is not null && data.CameraAvailable != CameraAvailable ||
                  (DateTime.UtcNow - lastRead).TotalSeconds >= (Automatic || Capturing || Solving ? 1 : Visible ? 4 : 15)))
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
                or "running" or "completed" or "error" or "auto" or "localSolve" or "paused")) throw new InvalidDataException();
            if (next.Id != data?.Id || next.Count != data.Count || next.State != data.State)
                confirm = "";
            if (next.LocalSeries && next.SquareMm is double mm)
                square = mm.ToString(CultureInfo.InvariantCulture).Replace('.', ',');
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

    async Task Command(string name)
    {
        if (name switch {
            "auto" => !CanAuto, "pause" => !CanPause,
            "capture" => !CanCapture, "solve" => !CanSolve, "reset" => !CanReset,
            "disable" => Locked || Active is null || Solving, _ => true }) return;
        if (name is "reset" or "disable" && confirm != name)
        {
            confirm = name;
            return;
        }
        // Snapshot the settings before awaiting anything that may redraw the page.
        using var request = new HttpRequestMessage(HttpMethod.Post, "api/calibration/" + name);
        request.Headers.Add("X-Scanner", "1");
        if (name == "auto")
            request.Content = JsonContent.Create(new AutoCalibration(SquareMm!.Value, LensPosition), Api.Default.AutoCalibration);
        if (name == "solve")
            request.Content = JsonContent.Create(new SolveCalibration(SquareMm!.Value), Api.Default.SolveCalibration);
        confirm = error = "";
        pending = name;
        ++revision;
        polling = false;
        await Notify();
        var ct = lifetime.Token;
        try
        {
            var client = Http;
            if (name == "capture")
                client = captureClient ??= new HttpClient { BaseAddress = Http.BaseAddress, Timeout = TimeSpan.FromSeconds(38) };
            using var response = await client.SendAsync(request, ct);
            if (!response.IsSuccessStatusCode)
                error = (await response.Content.ReadFromJsonAsync(Api.Default.Failure, ct))?.Error
                        ?? "Commande refusée par le Pi.";
            else if (name == "disable") metric = false;
            else if (name == "reset") lensPosition = "";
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
