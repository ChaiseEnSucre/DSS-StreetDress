// Interior mapping window (URP). A box room is ray-traced behind the glass and textured from a cube atlas
// made of real room photographs; a curtain/blind layer sits a few cm behind the glass; glass adds a fresnel reflection.
// Each window gets its own room, rotation, lamp colour and on/off state from a hash of its centre.
Shader "DSS/InteriorWindow"
{
    Properties
    {
        _Rooms ("Rooms atlas (6 faces x N rooms)", 2D) = "black" {}
        _RoomCount ("Room count", Float) = 8
        _Fronts ("Curtains / blinds atlas (4x4, RGBA)", 2D) = "clear" {}
        _Orig ("Original window atlas (signs)", 2D) = "black" {}
        _Tiles ("Atlas tiles per side of the mesh UV", Float) = 4
        _Margin ("UV margin inside a tile", Float) = 0
        _RoomSize ("Room width, height, depth (m)", Vector) = (3.2, 2.6, 3.5, 0)
        _Brightness ("Brightness", Float) = 1
        _OffRatio ("Share of dark rooms", Range(0,1)) = 0.3
        _FrontRatio ("Share of windows with curtains or blinds", Range(0,1)) = 0.75
        _SignTiles ("Sign tiles (index = j*4+i), -1 = none", Vector) = (11, 13, -1, -1)
        _ForceOff ("Force dark", Float) = 0
        _MinY ("Lowest window centre (m)", Float) = 3.2
        _MaxSize ("Largest window (m)", Vector) = (1.8, 2.0, 0, 0)
    }
    SubShader
    {
        Tags { "RenderType"="Opaque" "Queue"="Geometry" }
        Pass
        {
            Name "Forward"
            Tags { "LightMode"="SRPDefaultUnlit" }
            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma target 3.5
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"

            TEXTURE2D(_Rooms); SAMPLER(sampler_Rooms);
            TEXTURE2D(_Fronts); SAMPLER(sampler_Fronts);
            TEXTURE2D(_Orig); SAMPLER(sampler_Orig);
            CBUFFER_START(UnityPerMaterial)
                float4 _Rooms_TexelSize;
                float _RoomCount, _Tiles, _Margin, _Brightness, _OffRatio, _FrontRatio, _ForceOff, _MinY;
                float4 _MaxSize;
                float4 _RoomSize, _SignTiles;
            CBUFFER_END

            struct A { float4 pos : POSITION; float3 nrm : NORMAL; float2 uv : TEXCOORD0; };
            struct V { float4 pos : SV_POSITION; float3 wpos : TEXCOORD0; float3 wnrm : TEXCOORD1; float2 uv : TEXCOORD2; };
            V vert(A i) { V o; o.wpos = TransformObjectToWorld(i.pos.xyz); o.pos = TransformWorldToHClip(o.wpos); o.wnrm = TransformObjectToWorldNormal(i.nrm); o.uv = i.uv; return o; }

            float hash(float3 p) { p = frac(p * 0.3183099 + 0.1); p *= 17.0; return frac(p.x * p.y * p.z * (p.x + p.y + p.z)); }

            // cube face lookup; room space x right, y up, z into the room == Blender (x, z, y) used to render the faces
            float2 faceUV(float3 d, out int face)
            {
                float3 b = float3(d.x, d.z, d.y);
                float3 a = abs(b); float3 f, u;
                if (a.y >= a.x && a.y >= a.z) { face = b.y > 0 ? 0 : 1; f = float3(0, sign(b.y), 0); u = float3(0, 0, 1); }
                else if (a.x >= a.z)          { face = b.x > 0 ? 2 : 3; f = float3(sign(b.x), 0, 0); u = float3(0, 0, 1); }
                else                          { face = b.z > 0 ? 4 : 5; f = float3(0, 0, sign(b.z)); u = b.z > 0 ? float3(0, -1, 0) : float3(0, 1, 0); }
                float3 r = cross(f, u);
                float k = dot(b, f);
                return float2(dot(b, r), dot(b, u)) / k * 0.5 + 0.5;
            }

            half4 frag(V i) : SV_Target
            {
                float2 t = i.uv * _Tiles; float2 tile = floor(t); float2 lu = frac(t);
                lu = saturate((lu - _Margin) / (1 - 2 * _Margin));
                float tileIdx = tile.y * _Tiles + tile.x;
                float row = (_Tiles - 1) - tile.y;                 // image rows count from the top
                float sIdx = row * _Tiles + tile.x;
                if (sIdx == _SignTiles.x || sIdx == _SignTiles.y)
                    return SAMPLE_TEXTURE2D(_Orig, sampler_Orig, i.uv) * _Brightness;

                // window frame from screen derivatives: world size of one local-uv unit, and the window centre
                float3 dpx = ddx(i.wpos), dpy = ddy(i.wpos); float2 dux = ddx(lu), duy = ddy(lu);
                float det = dux.x * duy.y - dux.y * duy.x; det = abs(det) < 1e-9 ? 1e-9 : det;
                float3 T = (dpx * duy.y - dpy * dux.y) / det;     // d(world)/d(u)
                float3 B = (dpy * dux.x - dpx * duy.x) / det;     // d(world)/d(v)
                float ww = max(length(T), 0.05), wh = max(length(B), 0.05);
                float3 N = normalize(i.wnrm); float3 Tn = normalize(T - N * dot(T, N)); float3 Bn = normalize(cross(N, Tn)) * sign(dot(cross(N, Tn), B));
                float3 centre = i.wpos - T * (lu.x - 0.5) - B * (lu.y - 0.5);
                // shopfronts, doors and big glass keep the game's own look: only upper-floor windows get a room
                if (centre.y < _MinY || ww > _MaxSize.x || wh > _MaxSize.y || abs(N.y) > 0.3)
                    return SAMPLE_TEXTURE2D(_Orig, sampler_Orig, i.uv) * _Brightness;
                float3 cell = floor(centre * 2.0 + 0.5);
                float h1 = hash(cell + 3.1), h2 = hash(cell + 7.7), h3 = hash(cell + 13.3), h4 = hash(cell + 21.9), h5 = hash(cell + 33.3);

                // ray in room space (metres): x right, y up, z into the room
                float3 vw = normalize(i.wpos - _WorldSpaceCameraPos);
                float3 d = float3(dot(vw, Tn), dot(vw, Bn), -dot(vw, N));
                d.z = max(d.z, 1e-3);
                float3 R = _RoomSize.xyz;
                float px = R.x * 0.5 + (lu.x - 0.5) * ww + (h1 - 0.5) * max(R.x - ww, 0);
                float py = 0.9 + lu.y * wh;
                float3 p = float3(clamp(px, 0.02, R.x - 0.02), clamp(py, 0.02, R.y - 0.02), 0);
                float3 tx = ((d > 0 ? R : 0) - p) / d;
                float tt = min(tx.x, min(tx.y, tx.z));
                float3 hit = p + d * tt;
                float3 dir = hit - R * 0.5;
                // random yaw for variety
                float a = h2 * 6.2831853; float ca = cos(a), sa = sin(a);
                dir = float3(dir.x * ca - dir.z * sa, dir.y, dir.x * sa + dir.z * ca);
                int face; float2 fuv = faceUV(dir, face);
                float room = floor(h3 * _RoomCount);
                float inset = 1.5 / 256.0;
                fuv = clamp(fuv, inset, 1 - inset);
                float2 auv = float2((face + fuv.x) / 6.0, 1 - (room + 1 - fuv.y) / _RoomCount);
                half3 col = SAMPLE_TEXTURE2D_LOD(_Rooms, sampler_Rooms, auv, 0).rgb;

                // lamp: warm or cool, sometimes dark
                bool off = (h4 < _OffRatio) || _ForceOff > 0.5;
                half3 lamp = lerp(half3(1.08, 0.95, 0.78), half3(0.85, 0.95, 1.1), step(0.75, h5));
                float fall = saturate(1.15 - tt / (R.z * 1.6));            // light fades towards the back
                col *= off ? half3(0.05, 0.055, 0.075) : lamp * lerp(0.7, 1.0, fall);

                // curtain / blind layer, 4 cm behind the glass, with parallax
                if (h1 * 0.7 + h5 * 0.3 < _FrontRatio)
                {
                    float3 fp = p + d * (0.04 / d.z);
                    float2 fl = float2((fp.x - (px - (lu.x - 0.5) * ww) + ww * 0.5) / ww, (fp.y - 0.9) / wh);
                    if (all(fl >= 0) && all(fl <= 1))
                    {
                        float fi = floor(hash(cell + 51.0) * 16);
                        float2 fuv2 = (float2(fmod(fi, 4), 3 - floor(fi / 4)) + fl) / 4.0;
                        half4 fc = SAMPLE_TEXTURE2D_LOD(_Fronts, sampler_Fronts, fuv2, 0);
                        fc.rgb *= off ? 0.12 : 1.0;
                        col = lerp(col, fc.rgb, fc.a);
                    }
                }
                // glass: fresnel reflection of the night street
                float fres = pow(1 - saturate(-dot(vw, N)), 4) * 0.6 + 0.04;
                col = lerp(col, half3(0.05, 0.06, 0.09), fres);
                // window edge shadow (frame depth)
                float2 e = min(lu, 1 - lu); col *= saturate(min(e.x * ww, e.y * wh) / 0.03) * 0.35 + 0.65;
                return half4(col * _Brightness, 1);
            }
            ENDHLSL
        }
        Pass
        {
            Name "DepthOnly"
            Tags { "LightMode"="DepthOnly" }
            ZWrite On ColorMask R
            HLSLPROGRAM
            #pragma vertex v2
            #pragma fragment f2
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            float4 v2(float4 p : POSITION) : SV_POSITION { return TransformObjectToHClip(p.xyz); }
            half f2() : SV_Target { return 0; }
            ENDHLSL
        }
    }
}
