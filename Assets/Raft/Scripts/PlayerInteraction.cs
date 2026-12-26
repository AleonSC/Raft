using UnityEngine;
using UnityEngine.InputSystem;

/// <summary>Finds what the player is looking at, shows its hint and uses it with E.</summary>
[RequireComponent(typeof(FirstPersonController))]
public class PlayerInteraction : MonoBehaviour
{
    [SerializeField] Transform view;
    [SerializeField] float reach = 2.8f;
    [Tooltip("How forgiving the aim is, in metres.")]
    [SerializeField] float aimRadius = 0.25f;

    readonly RaycastHit[] hits = new RaycastHit[16];
    InputAction use;
    Interactable target;
    GUIStyle style;

    public FirstPersonController Controller { get; private set; }

    /// <summary>While set, E always goes to this, wherever the player looks.</summary>
    public Interactable Busy { get; set; }

    /// <summary>Whether E is held down.</summary>
    public bool Using => use.IsPressed();

    void Awake()
    {
        Controller = GetComponent<FirstPersonController>();
        use = new InputAction("Use", InputActionType.Button, "<Keyboard>/e");
        use.AddBinding("<Gamepad>/buttonWest");
    }

    void OnEnable() => use.Enable();

    void OnDisable() => use.Disable();

    void OnDestroy() => use.Dispose();

    void Update()
    {
        target = Busy != null ? Busy : Look();
        if (target != null && use.WasPressedThisFrame())
            target.Use(this);
    }

    Interactable Look()
    {
        // Exactly what is in the middle of the view first, then whatever is close to it.
        const QueryTriggerInteraction Triggers = QueryTriggerInteraction.Collide;
        Interactable exact = Nearest(Physics.RaycastNonAlloc(view.position, view.forward, hits, reach, Physics.AllLayers, Triggers));
        if (exact != null) return exact;
        return Nearest(Physics.SphereCastNonAlloc(view.position, aimRadius, view.forward, hits, reach, Physics.AllLayers, Triggers));
    }

    Interactable Nearest(int count)
    {
        Interactable best = null;
        float nearest = float.MaxValue;
        for (int i = 0; i < count; i++)
        {
            if (hits[i].collider.isTrigger && hits[i].distance < nearest &&
                hits[i].collider.TryGetComponent(out Interactable found))
            {
                best = found;
                nearest = hits[i].distance;
            }
        }
        return best;
    }

    void OnGUI()
    {
        // Whatever took the player this very frame already has the say.
        Interactable shown = Busy != null ? Busy : target;
        string hint = shown != null ? shown.Hint : null;
        if (string.IsNullOrEmpty(hint)) return;

        style ??= new GUIStyle(GUI.skin.label) { alignment = TextAnchor.MiddleCenter, fontStyle = FontStyle.Bold };
        style.fontSize = Mathf.Max(14, Screen.height / 36);
        var area = new Rect(0f, Screen.height * 0.78f, Screen.width, style.fontSize * 2f);
        var shadow = new Rect(area.x + 2f, area.y + 2f, area.width, area.height);
        style.normal.textColor = new Color(0f, 0f, 0f, 0.7f);
        GUI.Label(shadow, hint, style);
        style.normal.textColor = Color.white;
        GUI.Label(area, hint, style);
    }
}
