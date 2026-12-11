using System.Collections;
using System.Linq;
using UnityEngine;

namespace MalaysianGarden
{
    /// <summary>
    /// Drives the comfort components without a human hand, so "tap confirms, hold recentres"
    /// can be checked by a command instead of by opinion. Only runs when the player is started
    /// with -selftest; in every other launch it costs one string comparison and does nothing.
    /// </summary>
    public class ComfortSelfTest : MonoBehaviour
    {
        int _passed;
        int _failed;

        void Start()
        {
            if (!System.Environment.GetCommandLineArgs().Contains("-selftest")) return;
            StartCoroutine(Run());
        }

        IEnumerator Run()
        {
            yield return null;

            var eye = GetComponentInChildren<Camera>();
            var button = GetComponentInChildren<ViewerButton>();
            var turn = GetComponentInChildren<ComfortTurn>();
            var teleport = GetComponentInChildren<GazeTeleport>();
            var card = GetComponentInChildren<PlantInfoCard>();
            var rig = transform;

            if (eye == null || button == null || turn == null || teleport == null || card == null)
            {
                Fail("one of camera/button/turn/teleport/card is missing");
                Finish();
                yield break;
            }

            Debug.Log($"[SelfTest] input path is {XrDetection.Path}");

            // 1. Recentre lands on the nearest marking and faces its bed.
            button.Recenter();
            yield return null;
            var layout = JsonUtility.FromJson<GardenLayout>(
                Resources.Load<TextAsset>("Garden/layout").text);
            var stand = new Vector2(rig.position.x, rig.position.z);
            var nearest = layout.beds
                .OrderBy(b => Vector2.Distance(stand, new Vector2(b.stand[0], b.stand[1])))
                .First();
            Check(Vector2.Distance(stand, new Vector2(nearest.stand[0], nearest.stand[1])) < 0.05f,
                "recentre lands on a landing mark");
            var look = new Vector3(nearest.center[0], 0f, nearest.center[1]) - rig.position;
            Check(Vector3.Dot(rig.forward, look.normalized) > 0.95f, "recentre faces the bed");

            // 2. Snap turn is exactly one step, and turning in place does not shift position.
            var beforeYaw = rig.eulerAngles.y;
            var beforePos = rig.position;
            turn.Turn(turn.stepDegrees);
            Check(Mathf.Abs(Mathf.DeltaAngle(beforeYaw, rig.eulerAngles.y) - turn.stepDegrees) < 0.5f,
                "the step is applied immediately");
            yield return null;
            yield return null;
            var delta = Mathf.DeltaAngle(beforeYaw, rig.eulerAngles.y);
            Check(Mathf.Abs(delta - turn.stepDegrees) < 0.5f, $"one step is {turn.stepDegrees} deg (got {delta:F1})");
            Check(Vector3.Distance(beforePos, rig.position) < 0.01f, "turning happens in place");

            // 3. Walking up to a bed and tapping confirms the plant under the reticle.
            var hibiscus = layout.beds.First(b => b.id == "hibiscus-bed");
            rig.position = new Vector3(hibiscus.stand[0], 0f, hibiscus.stand[1]);
            var toBed = new Vector3(hibiscus.center[0], 0f, hibiscus.center[1]) - rig.position;
            rig.rotation = Quaternion.LookRotation(toBed, Vector3.up);
            eye.transform.localRotation = Quaternion.Euler(8f, 0f, 0f);
            yield return null;
            yield return null;
            button.Confirm();
            yield return null;
            Check(card.IsVisible, "tap opens the plant card");
            Check(card.LastSpecies != null, $"card names a species ({card.LastSpecies}/{card.LastStage})");

            // 4. Teleport moves the rig, and a second recentre brings it back to a mark.
            teleport.TeleportTo(new Vector3(0f, 0f, -6f));
            yield return null;
            Check(Vector3.Distance(rig.position, new Vector3(0f, 0f, -6f)) < 0.05f, "teleport moves the rig");
            button.Recenter();
            yield return null;
            Check(Vector2.Distance(new Vector2(rig.position.x, rig.position.z),
                    new Vector2(nearest.stand[0], nearest.stand[1])) < 3.5f,
                "recentre works after teleporting");

            Finish();
        }

        void Check(bool ok, string what)
        {
            if (ok) _passed++;
            else _failed++;
            Debug.Log($"[SelfTest] {(ok ? "PASS" : "FAIL")} {what}");
        }

        void Fail(string what)
        {
            _failed++;
            Debug.LogError($"[SelfTest] FAIL {what}");
        }

        void Finish()
        {
            Debug.Log($"[SelfTest] result {( _failed == 0 ? "PASS" : "FAIL")} {_passed} passed, {_failed} failed");
            Application.Quit(_failed == 0 ? 0 : 1);
        }
    }
}
