using System.IO;
using UnityEditor;

/// <summary>Keeps the import settings of the generated art correct whenever it is re-exported.</summary>
class RaftAssetImport : AssetPostprocessor
{
    const string ArtFolder = "Assets/Raft/Art/";

    public override uint GetVersion() => 3;

    void OnPreprocessModel()
    {
        if (!assetPath.StartsWith(ArtFolder)) return;
        var model = (ModelImporter)assetImporter;
        model.materialImportMode = ModelImporterMaterialImportMode.None;
        model.animationType = ModelImporterAnimationType.None;
        model.importAnimation = false;
        model.importCameras = false;
        model.importLights = false;
        string name = Path.GetFileNameWithoutExtension(assetPath);
        bool shapeOnly = name.EndsWith("Collider");
        bool noTextures = assetPath.StartsWith(ArtFolder + "Watcher/");
        model.isReadable = shapeOnly || name == "Island";       // used for collisions
        model.importTangents = shapeOnly || noTextures ? ModelImporterTangents.None : ModelImporterTangents.CalculateMikk;
    }

    void OnPreprocessTexture()
    {
        if (!assetPath.StartsWith(ArtFolder)) return;
        var texture = (TextureImporter)assetImporter;
        string name = Path.GetFileNameWithoutExtension(assetPath);
        if (name.EndsWith("Normal") || name.EndsWith("Ripples"))
            texture.textureType = TextureImporterType.NormalMap;
        else
            texture.sRGBTexture = name.EndsWith("Albedo");
        texture.maxTextureSize = 4096;
        texture.anisoLevel = 8;
    }
}
