using System.Net.Http.Json;
using Microsoft.AspNetCore.Components.Routing;

namespace Vela;

public partial class App
{
    readonly CancellationTokenSource lifetime = new();
    Profile profile = Profile.All[2];
    int settleMs = 1000;
    bool online, failed, sending, confirmed, edited, historyFailed, showAll;
    long revision;
    DateTime lastStatus, lastHistory;
    Status? status;
    Scan[] history = [];
    CalibrationGuide.ScanOptions calibration;
    string error = "";
    bool CalibrationPage;
    string Title => CalibrationPage ? "Calibration de la caméra" : "Acquisition 3D";

    bool Busy => status?.State is "running" or "stopping";
    bool Tracking => status is { Total: > 0 } && !edited;
    bool HasPhoto => Tracking && status is { Photo.Length: > 0 };
    bool HardwareReady => status is { CameraAvailable: true, MotorsAvailable: true };
    bool CanStart => online && !Busy && !sending && HardwareReady && confirmed
                     && !calibration.CameraBusy && (!calibration.Metric || calibration.ReferenceMm.HasValue)
                     && (!checkCube || CubeReady && CubeDimensions is not null)
                     && DateTime.UtcNow - lastStatus < TimeSpan.FromSeconds(6);
    static string MeshLabel(bool metric) => metric ? "Maillage PLY · mm" : "Maillage PLY";

    void SetCalibration(CalibrationGuide.ScanOptions next)
    {
        if (next.NodeBusy != calibration.NodeBusy) lastNode = DateTime.MinValue;
        if (next.Metric != calibration.Metric || next.ReferenceMm != calibration.ReferenceMm ||
            next.CameraBusy != calibration.CameraBusy) confirmed = false;
        calibration = next;
    }
    int Percent => (int)(100L * status!.Taken / status.Total);
    // The Pi estimates a physical scan with one second of settling per photo.
    long? EstimatedMs => online && !Busy && status?.Estimates is { } estimates
                       && estimates.TryGetValue(profile.Id, out long baseline) && baseline > 0
                       ? baseline + (settleMs - 1000L) * profile.Count : null;

    static string Duration(long ms)
    {
        if (ms <= 0) return "0 s";
        if (ms < 1000) return "< 1 s";
        long seconds = ms / 1000;
        if (seconds < 60) return $"{seconds} s";
        if (seconds < 3600) return $"{seconds / 60} min {seconds % 60:00} s";
        return $"{seconds / 3600} h {seconds / 60 % 60:00} min";
    }

    static string Degrees(double n) => n.ToString("0.###").Replace('.', ',') + "°";
    static string Pressed(bool value) => value ? "true" : "false";
    static string Label(string state) => state switch
    {
        "idle" => "Prêt", "running" => "En cours", "stopping" => "Arrêt en cours",
        "completed" => "Terminé", "error" => "Erreur", "cancelled" => "Interrompu", _ => "Indisponible"
    };
    string Phase => status!.State == "stopping" ? "Arrêt en cours" : status.Phase switch
    {
        "preparing" => "Préparation", "lifting" => "Montée du bras", "rotating" => "Rotation du plateau",
        "settling" => "Stabilisation", "capturing" => "Prise de vue", _ => Label(status.State)
    };

    void Change(Profile choice, int delay)
    {
        profile = choice;
        settleMs = delay;
        edited = true;
        confirmed = false;
    }

    protected override Task OnInitializedAsync()
    {
        CalibrationPage = IsCalibration(Navigation.Uri);
        Navigation.LocationChanged += LocationChanged;
        return Poll(lifetime.Token);
    }

    bool IsCalibration(string url) =>
        Navigation.ToBaseRelativePath(url).Split('?', '#')[0].TrimEnd('/')
            .Equals("calibration", StringComparison.OrdinalIgnoreCase);

    void LocationChanged(object? sender, LocationChangedEventArgs args)
    {
        bool next = IsCalibration(args.Location);
        if (next == CalibrationPage) return;
        CalibrationPage = next;
        confirmed = false;
        lastNode = DateTime.MinValue;
        StateHasChanged();
    }

    async Task Poll(CancellationToken ct)
    {
        while (!ct.IsCancellationRequested)
        {
            if (!sending)
            {
                long request = revision;
                try
                {
                    var current = await Http.GetFromJsonAsync("api/status", Api.Default.Status, ct);
                    if (revision == request) Accept(current);
                }
                catch (Exception) when (!ct.IsCancellationRequested)
                {
                    if (revision == request) Disconnect();
                }
                StateHasChanged();
                if (online && !nodePolling && !nodeSending &&
                    DateTime.UtcNow - lastNode > TimeSpan.FromSeconds(Reconstructing ? 1 : 7))
                {
                    lastNode = DateTime.UtcNow;
                    _ = RefreshNode(ct);
                }
                if (online && DateTime.UtcNow - lastHistory > TimeSpan.FromSeconds(15))
                {
                    lastHistory = DateTime.UtcNow;
                    _ = RefreshHistory(revision, ct);
                }
            }
            await Task.Delay(Busy ? 800 : 2000, ct);
        }
    }

    void Accept(Status? next)
    {
        if (next is null || next.State is not ("idle" or "running" or "stopping" or "completed" or "cancelled" or "error"))
            throw new InvalidDataException();
        if (status?.Id != next.Id || status?.State != next.State ||
            status?.CameraAvailable != next.CameraAvailable || status.MotorsAvailable != next.MotorsAvailable)
        {
            if (next.State is "running" or "stopping" || status?.Id != next.Id || !next.CameraAvailable || !next.MotorsAvailable)
                ClearCube();
            if (next.CubeMm is not null || status?.CubeMm is not null) lastNode = DateTime.MinValue;
            confirmed = edited = false;
            lastHistory = DateTime.MinValue;
            if (next.Total > 0)
                (profile, settleMs) = (Profile.Find(next.Profile), next.SettleMs);
        }
        status = next;
        lastStatus = DateTime.UtcNow;
        online = true;
        failed = false;
    }

    void Disconnect()
    {
        online = confirmed = false;
        failed = true;
    }

    async Task RefreshHistory(long request, CancellationToken ct)
    {
        try
        {
            var scans = await Http.GetFromJsonAsync("api/scans", Api.Default.ScanArray, ct);
            if (revision != request) return;
            history = scans ?? [];
            historyFailed = false;
        }
        catch (Exception)
        {
            if (revision == request) historyFailed = true;
        }
        if (!ct.IsCancellationRequested) StateHasChanged();
    }

    async Task Start()
    {
        if (!CanStart) return;
        var settings = new Settings(profile.Id, settleMs, confirmed, calibration.ReferenceMm,
                                    checkCube ? CubeDimensions : null);
        await Submit("api/scans", JsonContent.Create(settings, Api.Default.Settings));
    }

    Task Stop() => Submit("api/stop", new StringContent("{}", System.Text.Encoding.UTF8, "application/json"));

    async Task Submit(string url, HttpContent body)
    {
        ++revision; // Ignore replies from polls begun before this command.
        sending = true;
        confirmed = false;
        error = "";
        try
        {
            using var request = new HttpRequestMessage(HttpMethod.Post, url) { Content = body };
            request.Headers.Add("X-Scanner", "1");
            using var response = await Http.SendAsync(request, lifetime.Token);
            if (response.IsSuccessStatusCode)
                Accept(await response.Content.ReadFromJsonAsync(Api.Default.Status, lifetime.Token));
            else
                error = (await response.Content.ReadFromJsonAsync(Api.Default.Failure, lifetime.Token))?.Error
                        ?? "Commande refusée par le Pi.";
        }
        catch (Exception)
        {
            Disconnect();
            error = "Le Pi n’a pas confirmé la commande. Vérifie l’état du scanner.";
        }
        finally { sending = false; }
    }

    public void Dispose()
    {
        Navigation.LocationChanged -= LocationChanged;
        lifetime.Cancel();
        lifetime.Dispose();
    }
}
