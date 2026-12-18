using System.Globalization;

namespace Vela;

public partial class App
{
    static readonly string[] CubeAxes = ["X", "Y", "Z"];
    static readonly string[] CubeDirections = ["09–03", "06–00", "Vertical"];
    readonly string[] caliperReadings = ["", "", ""];
    bool checkCube;

    // A configured but offline node can collect the reserved job when it reconnects.
    bool CubeReady => online && !Busy && !sending && status is { Simulation: false }
        && calibration is { Metric: true, ReferenceMm: not null, CameraBusy: false, NodeBusy: false }
        && !nodeFailed && !nodeSending && node?.Enabled == true && !Reconstructing;

    bool WaitingForCubePhotos => Busy && status!.CubeMm is { Length: 3 } &&
        node?.ScanId == status.Id && node.State == "queued";

    static double? CaliperMm(string text) =>
        double.TryParse(text.Trim().Replace(',', '.'), NumberStyles.AllowDecimalPoint,
                        CultureInfo.InvariantCulture, out var value) && value is >= 40 and <= 60
                        ? value : null;

    double[]? CubeDimensions => CaliperMm(caliperReadings[0]) is double x &&
                                CaliperMm(caliperReadings[1]) is double y &&
                                CaliperMm(caliperReadings[2]) is double z ? [x, y, z] : null;

    void ClearCube()
    {
        checkCube = false;
        Array.Fill(caliperReadings, "");
        confirmed = false;
    }

    void ToggleCube()
    {
        confirmed = false;
        if (!checkCube) ClearCube();
    }

    void PrepareCube()
    {
        if (!CubeReady) return;
        checkCube = true;
        confirmed = false;
        Navigation.NavigateTo("/#cube");
    }
}
