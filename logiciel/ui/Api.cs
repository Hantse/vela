using System.Text.Json.Serialization;

namespace Vela;

record Settings(string Profile, int SettleMs, bool Confirmed, bool Simulation);
public record Status(bool Simulation, string State, string Phase, string Id, int Taken, int Total,
              int Ring, int View, double Angle, double Elevation, int Views, int Rings, string Profile,
              int SettleMs, string Message, string Photo, Dictionary<string, long>? Estimates,
              int CaptureMs, bool Calibrated, long ElapsedMs, long RemainingMs);
record Scan(string Id, string Profile, bool Simulation, string State, int Taken, int Total, long StartedAt, string Download, string? Mesh);
record Reconstruction(bool Enabled, bool Online, string ScanId, string State, int Progress,
                      string Message, string Download);
record Failure(string Error);

[JsonSourceGenerationOptions(PropertyNamingPolicy = JsonKnownNamingPolicy.CamelCase)]
[JsonSerializable(typeof(Settings))]
[JsonSerializable(typeof(Status))]
[JsonSerializable(typeof(Scan[]))]
[JsonSerializable(typeof(Reconstruction))]
[JsonSerializable(typeof(Failure))]
partial class Api : JsonSerializerContext { }
