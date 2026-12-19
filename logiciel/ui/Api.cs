using System.Text.Json.Serialization;

namespace Vela;

record Settings(string Profile, int SettleMs, bool Confirmed,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] double? ReferenceMm = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] double[]? CubeMm = null);
record CameraProfile(int Width, int Height, double[] Params, double Rms, int Used);
record Calibration(bool CameraAvailable, bool Enabled, double? Focus, int Width, int Height, string Id,
    int Count, string LastPhoto, string State, string Message, CameraProfile? Profile,
    bool Local, bool Automatic, int Attempts, int Target, double? SquareMm, bool FixedByConfig, bool LocalSeries);
record AutoCalibration(double SquareMm, double? Focus);
record SolveCalibration(double SquareMm);
public record Status(bool CameraAvailable, bool MotorsAvailable, string HardwareMessage,
              string State, string Phase, string Id, int Taken, int Total,
              int Ring, int View, double Angle, double Elevation, int Views, int Rings, string Profile,
              int SettleMs, string Message, string Photo, Dictionary<string, long>? Estimates,
              int CaptureMs, bool Calibrated, long ElapsedMs, long RemainingMs, double[]? CubeMm = null);
public record Scan(string Id, string Profile, string State, int Taken, int Total, long StartedAt,
            string Download, string? Mesh, bool Metric = false, double[]? CubeMm = null,
            double[]? CubeMeasuredMm = null, double[]? CubeDeltaMm = null, bool CubeError = false);
public record Reconstruction(bool Enabled, bool Online, string ScanId, string State, int Progress,
                      string Message, string Download, string Kind = "scan", bool Metric = false);
record Failure(string Error);
record PublishingState(bool Enabled, bool Configured);
record PublishingCredentials(string ClientId, string ApiKey);
record ChangePublishingCredentials(PublishingCredentials? Credentials);
record PublishingSubmission(string Title, string Description, string Manufacturer, string Model, string Revision,
    string Category, string[] Tags, string License, bool Consent);
record PublishingReceipt(string Id, string Status);


[JsonSourceGenerationOptions(PropertyNamingPolicy = JsonKnownNamingPolicy.CamelCase)]
[JsonSerializable(typeof(Settings))]
[JsonSerializable(typeof(Calibration))]
[JsonSerializable(typeof(AutoCalibration))]
[JsonSerializable(typeof(SolveCalibration))]
[JsonSerializable(typeof(Status))]
[JsonSerializable(typeof(Scan[]))]
[JsonSerializable(typeof(Reconstruction))]
[JsonSerializable(typeof(Failure))]
[JsonSerializable(typeof(PublishingState))]
[JsonSerializable(typeof(ChangePublishingCredentials))]
[JsonSerializable(typeof(PublishingSubmission))]
[JsonSerializable(typeof(PublishingReceipt))]
partial class Api : JsonSerializerContext { }
