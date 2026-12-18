namespace Vela;

record Profile(string Id, string Name, int Views, int[] Elevations)
{
    public int Count => Views * Elevations.Length;
    public string Detail => $"{360 / Views}° par vue · {Elevations.Length} séries";
    public static readonly Profile[] All =
    [
        new("low", "Low", 8, [15,30]),
        new("medium", "Medium", 12, [15,30]),
        new("high", "High", 24, [10,20,30,40,45]),
        new("very-high", "Very High", 72, [5,10,15,20,25,30,35,40,45]),
    ];
    public static Profile Find(string id) => All.FirstOrDefault(p => p.Id == id) ?? All[2];
}
