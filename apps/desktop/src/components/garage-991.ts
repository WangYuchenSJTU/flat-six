import * as THREE from "three";
import subparts991Seed from "../../../../data/seed/xray/parts-991-subparts.json";
import crestUrl from "../assets/porsche-crest.webp";

export const CARRERA_991_BODY_REL = "flat-six/carrera-s-991-1.glb";

export type Carrera991OemMeta = {
  nameZh: string;
  oemNumber: string;
  relatedOems?: readonly string[];
  petGroup: string;
  applicability: string;
  sharedWith981?: "shared" | "partial" | "specific";
};

export type Carrera991SubPartMeta = Carrera991OemMeta & {
  assemblyId: string;
  meshName: string;
  defaultSkus?: readonly string[];
};

export type Carrera991PartMeta = {
  meshName: string;
  label: string;
  defaultSkus: readonly string[];
  section: "exterior" | "interior";
  oemMeta?: Carrera991OemMeta;
};

export type Carrera991XrayStructureId = "all" | "biw" | "mechanical" | "air" | "lines";

export type Carrera991XrayMeta = {
  id: string;
  label: string;
  structure: Exclude<Carrera991XrayStructureId, "all">;
  defaultSkus: readonly string[];
  modelStatus: "verified-shared" | "blender-oem" | "missing";
  statusNote: string;
};

export const CARRERA_991_XRAY_CHIPS: ReadonlyArray<{
  id: Carrera991XrayStructureId;
  labelZh: string;
}> = [
  { id: "all", labelZh: "全部" },
  { id: "biw", labelZh: "白车身" },
  { id: "mechanical", labelZh: "机械" },
  { id: "air", labelZh: "进排气" },
  { id: "lines", labelZh: "管路与散热" },
];

export const CARRERA_991_XRAY_ASSEMBLIES: readonly Carrera991XrayMeta[] = [
  {
    id: "pm991-biw",
    label: "白车身结构骨架（BIW 钢铝混合）",
    structure: "biw",
    defaultSkus: [],
    modelStatus: "blender-oem",
    statusNote: "Blender 4.3 参数化 991.1 钢铝混合白车身（依据 WM 5X00IN / WM 4495TW 与外壳全顶点审计，PET 801-* 10 模块 + 36 硬点，零外壳/底盘穿模）",
  },
  {
    id: "pm991-engine",
    label: "后置水平对置六缸发动机（3.8L MA1.03）",
    structure: "mechanical",
    defaultSkus: [
      "991-oil-filter",
      "991-engine-oil",
      "991-spark-plugs",
      "991-coil-pack",
      "991-serpentine-belt",
    ],
    modelStatus: "blender-oem",
    statusNote: "Blender 4.3 v2 7视图精修 2K PBR（IoU 0.906 / EF1 0.630，依据 PET 101-005/103-000/101-010 与 991 维修手册，5 分件）",
  },
  {
    id: "pm991-driveline",
    label: "PDK 双离合变速箱与后桥传动",
    structure: "mechanical",
    defaultSkus: ["991-pdk-fluid", "991-pdk-gear-oil"],
    modelStatus: "blender-oem",
    statusNote: "Blender 4.3 v2 7视图精修 2K PBR（IoU 0.801 / EF1 0.554，ZF 7DT45 PDK + 侧油冷 + 外花键后半轴，4 分件）",
  },
  {
    id: "pm991-suspension",
    label: "前后底盘悬架与转向",
    structure: "mechanical",
    defaultSkus: ["991-tire-front", "991-tire-rear", "991-tpms-sensor"],
    modelStatus: "blender-oem",
    statusNote: "Blender 4.3 v2 双轴 7视图精修 2K PBR（前麦弗逊+电动转向机 EF1 0.631 + 后五连杆 LSA+V拉杆 EF1 0.610，6 分件）",
  },
  {
    id: "pm991-intake",
    label: "后置进气总成、空滤与 Sound Symposer",
    structure: "air",
    defaultSkus: ["991-air-filter"],
    modelStatus: "blender-oem",
    statusNote: "Blender 4.3 v2 7视图精修 2K PBR（IoU 0.801 + Sound Symposer IoU 0.769，双腔可变共振进气+节气门+双口后空滤箱+独立可点选 PR I155 Sound Symposer 声浪膜片阀/Pierburg 电磁阀 7PP.906.270/波纹管与后防火墙声学导管，5 分件）",
  },
  {
    id: "pm991-exhaust",
    label: "后置双边四出排气系统（991.1 Carrera S）",
    structure: "air",
    defaultSkus: [],
    modelStatus: "blender-oem",
    statusNote: "Blender 4.3 v7 非PSE原厂真四出 7视图精修 2K PBR（单体横置中鼓+短波纹管侧鼓+对称Y型分叉真四出，三元底面抬高至与油底壳齐平 Y=0.152m，芭蕉118mm缸距对齐MA1.03，7 分件）",
  },
  {
    id: "pm991-fuel",
    label: "前置燃油箱与供给系统",
    structure: "air",
    defaultSkus: [],
    modelStatus: "blender-oem",
    statusNote: "Blender 4.3 v3 7视图精修 2K PBR（10 个独立 OEM 分件：64L 吹塑油箱 + 白色泵顶法兰/12齿锁环 + 主副液位传感器与 EKP 模块 + 底部双钢绑带/蓝色支架 + S弯加注管/绿阀 + 滚花防丢油箱盖 + 中通道低压供油硬管 + MA1.03 高压油泵 HPFP + 左右 DFI 不锈钢共轨/轨压传感器 + 6缸直喷喷油嘴）",
  },
  {
    id: "pm991-evap",
    label: "活性碳罐与油气回收（EVAP）",
    structure: "air",
    defaultSkus: [],
    modelStatus: "blender-oem",
    statusNote: "Blender 4.3 v1 7视图精修 2K PBR（IoU 0.811 / HERO 0.869 / FRONT 0.880，6 个独立 OEM 分件：加强网格活性炭罐 + 防石击托罩与镀锌斜撑支架 + 呼吸滤芯/DMTL 诊断泵 + 油箱排气管 + 中通道净化硬管 + 后机舱电磁净化阀）",
  },
  {
    id: "pm991-cooling",
    label: "前置水冷散热系统",
    structure: "lines",
    defaultSkus: ["991-coolant"],
    modelStatus: "blender-oem",
    statusNote: "Blender 4.3 991.1 实车校准 2K PBR（非X51标配双侧前置铝水箱+冷凝器+7叶电子扇+导风罩+中通道双冷却硬管，3 分件，与白车身/底盘零穿模）",
  },
  {
    id: "pm991-oil-cooling",
    label: "机油冷却与热交换管路",
    structure: "lines",
    defaultSkus: ["991-engine-oil", "991-oil-filter"],
    modelStatus: "blender-oem",
    statusNote: "Blender 4.3 v2 7视图精修 2K PBR（IoU 0.818 / EF1 0.567，MA1.03 一体机滤/油冷/AOS 座 + 前接 PDK 热交换硬管，3 分件）",
  },
  {
    id: "pm991-brakes",
    label: "制动助力、PSM/ABS 与四轮制动总成",
    structure: "lines",
    defaultSkus: ["991-brake-fluid", "991-front-brake-pads", "991-rear-brake-pads"],
    modelStatus: "blender-oem",
    statusNote: "Blender 4.3 v3 真车实拍精修 2K PBR（12 个独立 OEM 分件：TRW 串联助力器 991.355.125.28 + 主缸/宽翻边梯形油壶 + Bosch 9.0 PSM/ABS 991.355.955.01 + 真空/四轮硬管 + 前 340mm/后 330mm 打孔铸铁盘 + V3 高精倒角镜面卫红前 6/后 4 活塞 Brembo 卡钳 991.351.423/424.15 & 991.352.423/424.14 + 铝挡泥板/EPB 驻车执行器与油管传感器，外观与透视模式共用且零穿模）",
  },
  {
    id: "pm991-electrical",
    label: "前舱蓄电池、高压配电与集雨槽总成",
    structure: "mechanical",
    defaultSkus: ["991-battery", "991-cabin-prefilter", "991-wiper-blades"],
    modelStatus: "blender-oem",
    statusNote: "Blender 4.3 v1 7视图精修 2K PBR（IoU 0.884 / REAR 0.933 / HERO 0.922 / FRONT 0.913 / BOTTOM 0.907，7 个独立 OEM 分件：12V 80Ah AGM 蓄电池 999.611.080.10 + 三凹槽钢托盘/横向支撑梁/跨顶紧固压条 991.504.151.10 + 正极翻盖/B+ 配电盒/负极 IBS 搭铁线束与排气管 991.611.013.02 + 副驾侧外置空调粗滤进气箱 991.572.371.00 + 防火墙空调膨胀阀/双铝硬管与暖风接头 991.573.921.00 + 博世前雨刮电机与压铸铝三角连杆 991.628.035.10 + 主驾侧前翼子板玻璃水壶/蓝色加注盖与水泵 991.528.705.90，全车零穿模）",
  },
];

export type Carrera991InteriorMeta = {
  id: string;
  label: string;
  interiorZone: "console" | "door-trim" | "seats" | "liner";
  defaultSkus: readonly string[];
  modelStatus: "verified-shared" | "blender-oem" | "missing";
  statusNote: string;
};

export const CARRERA_991_INTERIOR_ASSEMBLIES: readonly Carrera991InteriorMeta[] = [
  {
    id: "pm991-int-console",
    label: "中控台与仪表下部共用总成（981↔991.1）",
    interiorZone: "console",
    defaultSkus: ["991-cabin-filter"],
    modelStatus: "verified-shared",
    statusNote:
      "981↔991.1 实测通用件（11 分件：PDK 排挡、PCM 3.1、573 自动空调、中控按键与双闪、BR/970 真皮侧板与扶手、583 吸烟者烟灰缸、仪表横向饰条、真皮下饰板与手套箱、转向柱护罩/组合拨杆/大灯/点火/电子手刹、PDK 踏板、自动防眩内后视镜；方向盘已升级为独立 991.1 专属 PR 840 SportDesign 拨片运动方向盘）",
  },
  {
    id: "pm991-int-doors",
    label: "左右车门内饰与门控硬件（981↔991.1 · 含682柏林之声）",
    interiorZone: "door-trim",
    defaultSkus: [],
    modelStatus: "verified-shared",
    statusNote:
      "981↔991.1 实测通用件（5 分件：BR/970 左右双色真皮车门饰板、门拉手、内开手柄、气囊盖、PR 682 Burmester 银色扬声器饰框、PR 748 主/副驾门窗与折叠后视镜开关、左右车门上下铰链/限位器/锁扣；车门密封条与侧窗压条为 991 Coupe 专属待建模）",
  },
  {
    id: "pm991-int-seats",
    label: "前排双色真皮座椅与安全带锁扣（981↔991.1 · BR/970）",
    interiorZone: "seats",
    defaultSkus: [],
    modelStatus: "verified-shared",
    statusNote:
      "981↔991.1 实测通用件（3 分件：BR/970 左右前排运动座椅骨架与真皮包覆、前排安全带锁扣与下固定点盖罩；2+2 后排座椅与后排安全带为 991 Coupe 专属待建模）",
  },
  {
    id: "pm991-int-frunk",
    label: "前备箱共用护盖与饰板（981↔991.1 · PET 807-000）",
    interiorZone: "liner",
    defaultSkus: ["991-battery", "991-cabin-prefilter"],
    modelStatus: "verified-shared",
    statusNote:
      "981↔991.1 前平台通用件（7 分件：蓄电池上护板、集雨槽护盖、左右翼子板内盖、补胎泵罩盖/支架、补胎液盖、锁挡板，与 991 专属 145L 深盆主地毯槽无缝衔接）",
  },
  {
    id: "pm991-int-dash-upper",
    label: "五圆仪表、仪表台上板与 Sport Chrono（991.1 专属）",
    interiorZone: "console",
    defaultSkus: [],
    modelStatus: "blender-oem",
    statusNote:
      "991.1 Carrera S 专属 Blender OEM 建模（11 分件：BR/970 黑色缝线真皮上仪表台与转向柱褶皱密封护套、五圆表遮光罩、S 版银色转速表底五圆组合仪表+4.6 英寸彩屏、PR 640 Sport Chrono 秒表、除霜风口托盘、3 个独立精修 PR 682 柏林之声中置/左右 AMT 高音喇叭罩、中央/两侧横向空调出风口、闭合态手套箱上方镀锌银杯架盖板、中控台后延段）",
  },
  {
    id: "pm991-int-rear-cabin",
    label: "2+2 后排座椅、后侧围柏林之声与后行李台（991.1 专属）",
    interiorZone: "seats",
    defaultSkus: [],
    modelStatus: "blender-oem",
    statusNote:
      "991.1 Coupe 2+2 专属 Blender OEM 建模（8 分件：BR/970 铂金灰左右桶形后座垫与可折叠靠背、后窗台板、左右双色后侧围饰板、3 个独立精修 PR 682 柏林之声左/右后环绕与 300W 后低音炮喇叭罩、后排三点式安全带与红色锁扣）",
  },
  {
    id: "pm991-int-cabin-liner",
    label: "Coupe A/B/C 柱、Carrera S 门槛、2+2 地毯与 145L 前备箱槽",
    interiorZone: "liner",
    defaultSkus: [],
    modelStatus: "blender-oem",
    statusNote:
      "991.1 Coupe 专属 Blender OEM 建模（6 分件：炭黑 Alcantara A/B/C 柱与 B 柱安全带高度调节环、Coupe 遮阳板与前排 PR 630 阅读顶灯、Carrera S 拉丝不锈钢迎宾踏板与无框门密封条、2+2 主地毯与 PR 810 四件套脚垫、145L 后驱前备箱深地毯槽与锁架饰板）",
  },
  {
    id: "pm991-int-sunroof",
    label: "PR 651 电动滑动/上掀天窗与驱动电机总成（991.1 专属）",
    interiorZone: "liner",
    defaultSkus: [],
    modelStatus: "blender-oem",
    statusNote:
      "Blender 4.3 v1 7视图精修 2K PBR（9 个独立 OEM 分件：弧形铝合金天窗框架与四角排水嘴、1H 铂银外滑式钢顶盖板、991.624.909.00 博世/伟巴斯特蜗轮驱动电机与 6 针霍尔防夹 ECU、左右挤压铝导轨/X 型举升连杆与双拉索导管、弹起式网格挡风扰流板、EPDM 密封胶条、Alcantara 推拉遮阳板与内框饰条、A/C 柱四角排水软管、顶棚三向控制开关与线束）",
  },
  {
    id: "pm991-int-burmester-doors",
    label: "PR 682 柏林之声前车门独立喇叭罩总成（4 分件 · 991.1 精修）",
    interiorZone: "door-trim",
    defaultSkus: [],
    modelStatus: "blender-oem",
    statusNote:
      "Blender 4.3 7视图精修 2K PBR（4 个独立 OEM 分件：左右前车门上部 100mm 中音喇叭罩 991.555.443/444.001E0、左右前车门下部 200mm 低音喇叭罩 991.555.581/582.00V08，3D 倒角拉丝铝外框 + 微孔蜂窝金属网面 + 镀铬 Burmester 铭牌条）",
  },
  {
    id: "pm991-int-steering",
    label: "PR 840 三辐 SportDesign 拨片运动方向盘与圆形安全气囊（991.1 专属）",
    interiorZone: "console",
    defaultSkus: [],
    modelStatus: "blender-oem",
    statusNote:
      "Blender 4.3 v2 7视图精修高精 PBR（31,282 面，IoU 0.828 / FRONT 0.879 / REAR 0.879 / HERO 0.851，4 个独立 OEM 分件：160×36 370mm Nappa 粒面真皮握环+3D 内圈缝线与 24 齿铸铝花键后轮毂 991.347.803.52A34 + 96 段纤薄拉丝电镀银三辐饰框与真实凹陷 SPORT/SPORT PLUS/LAUNCH CONTROL 指示窗 + 弯月锻造拉丝铝 PDK 左−/右+ 换挡拨片 + 圆形缝线真皮安全气囊与官方浮雕保时捷盾徽 991.803.089.03A34）",
  },
  {
    id: "pm991-int-steering-column",
    label: "转向柱与方向盘衔接总成（游丝、花键主轴与调节手柄 · 991.1）",
    interiorZone: "console",
    defaultSkus: [],
    modelStatus: "blender-oem",
    statusNote:
      "Blender 4.3 7视图精修 PBR（4 个独立 OEM 分件：7PP.953.568.BB 时钟弹簧游丝与转向角传感器含 12 点位安全黄气囊插头与 12 针多功能插座 + 991.613.051.501E0 组合开关防尘收口环/拉丝钢上轴承套/双耳铸铝安装支架 + 991.347.019.07 28 齿花键钢质转向主轴/吸能溃缩外管柱/铸铝后万向节叉头 + 991.347.821.001E0 手动四向调节锁紧手柄与下护罩底部防尘护壳）",
  },
];

const INTERIOR_BY_ID = new Map<string, Carrera991InteriorMeta>(
  CARRERA_991_INTERIOR_ASSEMBLIES.map((a) => [a.id, a]),
);

export function carrera991InteriorById(id: string): Carrera991InteriorMeta | undefined {
  return INTERIOR_BY_ID.get(id);
}

const XRAY_BY_ID = new Map<string, Carrera991XrayMeta>(
  CARRERA_991_XRAY_ASSEMBLIES.map((a) => [a.id, a]),
);

export function carrera991XrayById(id: string): Carrera991XrayMeta | undefined {
  return XRAY_BY_ID.get(id);
}

export const CARRERA_991_SUBPARTS: readonly Carrera991SubPartMeta[] =
  subparts991Seed.subparts as Carrera991SubPartMeta[];

const SUBPARTS_BY_ASSEMBLY = new Map<string, Carrera991SubPartMeta[]>();
const SUBPART_BY_KEY = new Map<string, Carrera991SubPartMeta>();
for (const sp of CARRERA_991_SUBPARTS) {
  let list = SUBPARTS_BY_ASSEMBLY.get(sp.assemblyId);
  if (!list) {
    list = [];
    SUBPARTS_BY_ASSEMBLY.set(sp.assemblyId, list);
  }
  list.push(sp);
  SUBPART_BY_KEY.set(`${sp.assemblyId}:${sp.meshName}`, sp);
}

export function carrera991SubPartsByAssembly(
  assemblyId: string,
): readonly Carrera991SubPartMeta[] {
  return SUBPARTS_BY_ASSEMBLY.get(assemblyId) ?? [];
}

export function carrera991SubPartByMesh(
  assemblyId: string,
  meshName: string,
): Carrera991SubPartMeta | undefined {
  const exact = SUBPART_BY_KEY.get(`${assemblyId}:${meshName}`);
  if (exact) return exact;
  if (!meshName.startsWith("tripo_part_")) {
    const stripped = meshName.replace(/_\d+$/, "");
    if (stripped !== meshName) {
      return SUBPART_BY_KEY.get(`${assemblyId}:${stripped}`);
    }
  }
  return undefined;
}

export const CARRERA_991_PARTS: readonly Carrera991PartMeta[] = [
  {
    meshName: "Porsche991__Car_Paint__body",
    label: "车身外观车漆（991.1 Coupe）",
    defaultSkus: [],
    section: "exterior",
    oemMeta: {
      nameZh: "白车身外覆件总成（铂银金属漆 1H / LM7T · 含部分 981 通用外饰件）",
      oemNumber: "991.503.901.00GRV",
      relatedOems: [
        "991.511.011.04GRV",
        "991.559.211.00",
        "991.537.613.02",
        "991.537.614.02",
        "991.505.703.00G2L",
        "991.505.803.00G2L",
        "991.504.601.00",
        "991.504.603.00",
        "991.504.605.00",
        "991.504.606.00",
      ],
      petGroup: "PET 801-040 / 801-070 / 803-000 / 804-020",
      applicability:
        "部分通用：前舱盖(991.511.011.04GRV)、盾徽(991.559.211.00)、外门把手(991.537.613/614.02)、前后牵引钩盖(991.505.703/803)及车底护板(991.504.601/603/605/606)为 981↔991.1 通用件；前/后杠面罩、翼子板、门壳、651 天窗车顶与电动尾翼为 991.1 专属待建模",
      sharedWith981: "partial",
    },
  },
  {
    meshName: "Porsche991__brake_caliper",
    label: "制动卡钳（铸铁前6/后4红卡钳）",
    defaultSkus: ["991-front-brake-pads", "991-rear-brake-pads"],
    section: "exterior",
    oemMeta: {
      nameZh: "前6活塞/后4活塞红色一体式制动卡钳（非PCCB）",
      oemNumber: "991.351.423.15",
      relatedOems: ["991.351.424.15", "991.352.423.14", "991.352.424.14"],
      petGroup: "PET 601-000 / 602-000",
      applicability: "991.1 Carrera S 铸铁制动标配红卡钳（前左 423.15 / 前右 424.15 / 后左 423.14 / 后右 424.14）",
    },
  },
  {
    meshName: "Porsche991__brake_disc",
    label: "制动盘与制动液系统",
    defaultSkus: ["991-brake-fluid", "991-front-pad-sensor", "991-rear-pad-sensor"],
    section: "exterior",
    oemMeta: {
      nameZh: "打孔通风铸铁制动盘（前340mm / 后330mm）",
      oemNumber: "991.351.403.01",
      relatedOems: ["991.351.404.01", "991.352.403.01", "991.352.404.01"],
      petGroup: "PET 601-000 / 602-000",
      applicability: "991.1 Carrera S 铸铁盘（前 340×34mm 左 403/右 404；后 330×28mm 左 403/右 404，非 PCCB）",
    },
  },
  {
    meshName: "Porsche991__wheel_rim_0",
    label: "20英寸 Carrera S 轮毂（选装423/446）",
    defaultSkus: ["991-tpms-sensor"],
    section: "exterior",
    oemMeta: {
      nameZh: "20 英寸 Carrera S 十辐铝合金轮毂（前 8.5J / 后 11J · 彩标轮盖与 TPM 与 981 通用）",
      oemNumber: "991.362.161.04",
      relatedOems: ["991.362.166.04", "7PP.601.150.A 88Z", "997.606.021.20"],
      petGroup: "PET 601-010",
      applicability:
        "部分通用：选装 PR 446 彩色盾徽轮盖(7PP.601.150.A 88Z)与 PR 483 胎压传感器(997.606.021.20)为 981↔991 通用件；轮毂本体(前 20×8.5J ET51 为 161.04 / 后 20×11J ET70 为 166.04)为 991.1 窄体专属",
      sharedWith981: "partial",
    },
  },
  {
    meshName: "Porsche991__tire_set",
    label: "前后轮胎（245/35 & 295/30 ZR20）",
    defaultSkus: ["991-tire-front", "991-tire-rear"],
    section: "exterior",
    oemMeta: {
      nameZh: "保时捷 N0/N1 认证夏季运动轮胎（20 英寸）",
      oemNumber: "N0/N1 规格（无单一 OEM 号）",
      petGroup: "PET 601-010",
      applicability: "前 245/35 ZR20 / 后 295/30 ZR20，匹配选装 423 轮毂与 483 TPM 胎压监控",
    },
  },
  {
    meshName: "Porsche991__rear_exhaust_trim",
    label: "双边四出排气尾喉与后机舱（3.8L MA1.03）",
    defaultSkus: ["991-oil-filter", "991-air-filter", "991-spark-plugs"],
    section: "exterior",
    oemMeta: {
      nameZh: "Carrera S 原厂双边四出镀铬排气尾喉",
      oemNumber: "991.111.761.61",
      relatedOems: ["991.111.762.72"],
      petGroup: "PET 202-000",
      applicability: "991.1 Carrera S 非 PSE 标配镀铬双出尾喉（左 761.61 / 右 762.72）",
    },
  },
  {
    meshName: "Porsche991__window_glass",
    label: "前后风挡与车窗玻璃",
    defaultSkus: ["991-wiper-blades"],
    section: "exterior",
    oemMeta: {
      nameZh: "Coupe 前夹层风挡玻璃与前雨刷系统（雨刷臂/片/轴帽 981↔991.1 通用）",
      oemNumber: "991.541.911.24",
      relatedOems: ["991.628.121.01", "991.628.122.02", "991.628.901.00", "991.628.305.00"],
      petGroup: "PET 805-000 / 904-000",
      applicability:
        "部分通用：前雨刷摆臂(991.628.121.01/122.02)、雨刷片(991.628.901.00)及轴帽(991.628.305.00)为 981↔991.1 通用件；前风挡/车门无框玻璃/后三角窗/后风挡玻璃本体为 991.1 Coupe 专属",
      sharedWith981: "partial",
    },
  },
  {
    meshName: "Porsche991__headlamp_front",
    label: "前大灯与日间行车灯",
    defaultSkus: [],
    section: "exterior",
    oemMeta: {
      nameZh: "前双氙气大灯总成与清洗系统（安定器/调光电机/清洗喷嘴 981↔991.1 通用）",
      oemNumber: "991.631.175.05",
      relatedOems: [
        "991.631.176.05",
        "991.618.323.03",
        "991.618.321.04",
        "991.631.327.02",
        "997.628.163.01",
        "997.628.263.00",
      ],
      petGroup: "PET 905-000 / 904-020",
      applicability:
        "部分通用：氙气安定器(991.618.323.03)、调光控制/马达(991.618.321.04/631.327.02)及大灯清洗喷嘴/喷嘴头(997.628.163.01/263.00)为 981↔991.1 通用件；前大灯总成(175/176)与前杠 LED 日行灯条(991.631.255/256)为 991.1 专属",
      sharedWith981: "partial",
    },
  },
  {
    meshName: "Porsche991__taillamp_rear_0",
    label: "后尾灯组",
    defaultSkus: [],
    section: "exterior",
    oemMeta: {
      nameZh: "LED 后尾灯总成（左/右）",
      oemNumber: "991.631.145.12",
      relatedOems: ["991.631.146.12"],
      petGroup: "PET 905-010",
      applicability: "991.1 窄体后驱 LED 尾灯（左 145.12 / 右 146.12；后继版本 -16）",
    },
  },
  {
    meshName: "Porsche991__side_repeater",
    label: "前翼子板侧面转向灯（981↔991.1 通用件）",
    defaultSkus: [],
    section: "exterior",
    oemMeta: {
      nameZh: "前翼子板侧面转向灯总成（左/右 · 欧/中规透明壳）",
      oemNumber: "991.631.155.02",
      relatedOems: ["991.631.156.02", "991.631.331.00", "999.631.138.90"],
      petGroup: "PET 905-000 · 图位 22–24",
      applicability:
        "981↔991.1 100% 通用件（左 155.02 / 右 156.02 后继 -03，灯座 991.631.331.00，黄色 5W 灯泡 999.631.138.90）",
      sharedWith981: "shared",
    },
  },
  {
    meshName: "Porsche991__third_brake_lamp",
    label: "高位制动灯（991.1 Coupe）",
    defaultSkus: [],
    section: "exterior",
    oemMeta: {
      nameZh: "后风挡上沿 / 尾翼高位 LED 制动灯",
      oemNumber: "991.631.181.03",
      relatedOems: ["991.631.181.04", "991.631.081.05"],
      petGroup: "PET 905-005 · 图位 12",
      applicability:
        "991.1 Coupe 高位制动灯（后继 -04；981 Spyder 亦借用同号 991.631.181.03，另 Coupe 尾翼下副刹车灯为 991.631.081.05）",
      sharedWith981: "shared",
    },
  },
  {
    meshName: "Porsche991__rear_reflector",
    label: "后保险杠反光条（左/右）",
    defaultSkus: [],
    section: "exterior",
    oemMeta: {
      nameZh: "后保险杠红色反光器（左/右）",
      oemNumber: "991.631.105.00",
      relatedOems: ["991.631.106.00"],
      petGroup: "PET 905-010",
      applicability: "991.1 窄体后驱后保险杠反光条（左 105.00 / 右 106.00，991 专属）",
      sharedWith981: "specific",
    },
  },
  {
    meshName: "Porsche991__exterior_mirror_trim",
    label: "外后视镜与金属饰件（选装748 · 镜壳/镜座/镜片 981 通用）",
    defaultSkus: [],
    section: "exterior",
    oemMeta: {
      nameZh: "电动可折叠外后视镜总成（选装 748 · 981↔991.1 共用上半总成）",
      oemNumber: "991.731.219.10",
      relatedOems: [
        "991.731.220.10",
        "991.731.619.00G2L",
        "991.731.620.00G2L",
        "991.731.719.021E0",
        "991.731.720.021E0",
        "991.731.035.04",
        "991.731.038.07",
      ],
      petGroup: "PET 809-050",
      applicability:
        "部分通用：PR 748 电动折叠镜座(219.10/220.10)、镜壳(619/620.00G2L)、下饰板(719/720.021E0)、镜片(035/038)与 981 通用；贴合车门的底座盖(991.731.819/820)与密封垫(991.731.823/824)为 991 专属",
      sharedWith981: "partial",
    },
  },
  {
    meshName: "Porsche991__exterior_trim_0",
    label: "前备箱与外部黑色饰件/格栅（含 981 通用前防撞梁/雷达/窗三角盖）",
    defaultSkus: ["991-cabin-prefilter", "991-battery"],
    section: "exterior",
    oemMeta: {
      nameZh: "前保险杠格栅、前防撞梁吸能件与车窗三角盖",
      oemNumber: "991.505.551.01",
      relatedOems: [
        "991.505.121.00",
        "991.505.777.00",
        "991.505.531.02",
        "991.537.551.031E0",
        "991.537.552.031E0",
        "958.505.535.00",
        "4H0.919.275.A",
        "7PP.919.133",
      ],
      petGroup: "PET 802-000 / 802-020 / 804-010",
      applicability:
        "部分通用：前防撞梁(991.505.121.00)、吸能泡沫(777.00)、行人保护支架(531.02)、车窗前三角外盖(991.537.551/552)、环境温度传感器(958.505.535.00)及泊车雷达/密封圈为 981↔991 通用；前杠格栅与后发动机舱格栅为 991 专属",
      sharedWith981: "partial",
    },
  },
  {
    meshName: "Cabin__991__interior_seats",
    label: "座舱轮廓占位壳（981 通用内饰已独立加载 · 其余待补 991 专属件）",
    defaultSkus: ["991-cabin-filter"],
    section: "interior",
    oemMeta: {
      nameZh: "黑色/铂金灰双色调真皮座舱内饰（BR / 选装 970）",
      oemNumber: "991.573.623.00",
      petGroup: "PET 807-000 / 809-000 / 813-000",
      applicability:
        "内饰视图已替换为 4 组 981↔991.1 通用 3D 总成（26 分件）；剩余 991.1 专属件（5 圆仪表、真皮上仪表台、840 拨片方向盘、640 计时器、2+2 后排、651 天窗顶篷）见 TODO 清单",
      sharedWith981: "partial",
    },
  },
];

const PART_BY_MESH = new Map<string, Carrera991PartMeta>(
  CARRERA_991_PARTS.map((p) => [p.meshName, p]),
);

const PICK_ALIAS_TO_PRIMARY: Record<string, string> = {
  Porsche991__wheel_rim_1: "Porsche991__wheel_rim_0",
  Porsche991__headlamp_drl: "Porsche991__headlamp_front",
  Porsche991__detail_R5Mtl: "Porsche991__headlamp_front",
  Porsche991__detail_Ln3Mtl: "Porsche991__headlamp_front",
  Porsche991__taillamp_rear_1: "Porsche991__taillamp_rear_0",
  Porsche991__taillamp_lens_0: "Porsche991__taillamp_rear_0",
  Porsche991__taillamp_lens_1: "Porsche991__taillamp_rear_0",
  Porsche991__detail_Ln15Mtl: "Porsche991__taillamp_rear_0",
  Porsche991__exterior_trim_1: "Porsche991__exterior_trim_0",
  Porsche991__detail_Meshesbody0661Mtl: "Porsche991__rear_reflector",
  Porsche991__third_brake_lamp_1: "Porsche991__third_brake_lamp",
  Porsche991__hood_crest: "Porsche991__body_paint",
  Porsche991__hood_crest_gasket: "Porsche991__body_paint",
  Porsche991__hood_crest_face: "Porsche991__body_paint",
};

export function normalizeCarrera991PickRef(meshName: string): string {
  return PICK_ALIAS_TO_PRIMARY[meshName] ?? meshName;
}

export function carrera991PartByMesh(
  meshName: string,
): Carrera991PartMeta | undefined {
  return PART_BY_MESH.get(normalizeCarrera991PickRef(meshName));
}

function primaryMaterialName(mesh: THREE.Mesh): string {
  const mat = Array.isArray(mesh.material) ? mesh.material[0] : mesh.material;
  return mat?.name || "";
}

type OemSurfaceOpts = {
  color: string;
  metalness: number;
  roughness: number;
  clearcoat?: number;
  clearcoatRoughness?: number;
  opacity?: number;
  transparent?: boolean;
  depthWrite?: boolean;
  doubleSide?: boolean;
  emissive?: string;
  emissiveIntensity?: number;
  keepMap?: boolean;
  keepEmissiveMap?: boolean;
  alphaTest?: number;
};

function applyOemMaterial(mesh: THREE.Mesh, opts: OemSurfaceOpts) {
  const prevMats = Array.isArray(mesh.material)
    ? mesh.material
    : mesh.material
      ? [mesh.material]
      : [];
  const src = prevMats[0] as THREE.MeshStandardMaterial | undefined;
  const map = opts.keepMap ? (src?.map ?? null) : null;
  const emissiveMap = opts.keepEmissiveMap ? (src?.emissiveMap ?? null) : null;

  const isTransparent = Boolean(opts.transparent);
  const usePhysical =
    (opts.clearcoat ?? 0) > 0 || isTransparent;
  const baseParams: THREE.MeshStandardMaterialParameters = {
    name: src?.name || mesh.name,
    color: new THREE.Color(opts.color),
    metalness: opts.metalness,
    roughness: opts.roughness,
    map,
    emissive: opts.emissive ? new THREE.Color(opts.emissive) : new THREE.Color(0x000000),
    emissiveIntensity: opts.emissive ? (opts.emissiveIntensity ?? 1) : 0,
    emissiveMap,
    transparent: isTransparent,
    opacity: opts.opacity ?? 1,
    depthWrite: opts.depthWrite ?? !isTransparent,
    alphaTest: opts.alphaTest ?? 0,
    side: opts.doubleSide ? THREE.DoubleSide : THREE.FrontSide,
  };
  const nextMat = usePhysical
    ? new THREE.MeshPhysicalMaterial({
        ...baseParams,
        clearcoat: opts.clearcoat ?? 0,
        clearcoatRoughness: opts.clearcoatRoughness ?? 0.04,
      })
    : new THREE.MeshStandardMaterial(baseParams);

  for (const m of prevMats) m.dispose();
  mesh.material = nextMat;
  mesh.userData.preserveGarageMaterial = true;
}

/**
 * Prepare `.local/flat-six/carrera-s-991-1.glb` for the unified garage viewer:
 * - Semantic mesh naming for paint, glass, interior, calipers, rims, tires, lamps, trim
 * - Authentic 2012/2013 991.1 Carrera S OEM PBR finishes across all 22 material slots
 *   (preserving embedded lamp/drilled-rotor/grille/cabin textures while stripping broken
 *   dummy metallicRoughness/scratch maps and removing coincident Z-fighting lamp duplicates)
 * - Normalize scale to 4.491 m real length, centered at X=0, Z=0, tires on Y=0
 */
export function prepareCarrera991(
  bodyScene: THREE.Object3D,
  opts?: { brakes?: string | null; onReady?: () => void },
) {
  const counts: Record<string, number> = {};
  const nextIndex = (key: string) => {
    const idx = counts[key] ?? 0;
    counts[key] = idx + 1;
    return idx;
  };
  const duplicatesToRemove: THREE.Mesh[] = [];

  bodyScene.traverse((obj) => {
    if (!(obj instanceof THREE.Mesh)) return;
    const matName = primaryMaterialName(obj);

    switch (matName) {
      case "11Mtl": {
        obj.name = "Porsche991__Car_Paint__body";
        // Strip the stock GLB's dummy solid-yellow metallicRoughnessTexture & scratch emissiveMap
        // so vehicle paint (1H Platinum Silver Metallic or user choice) renders true metallic clearcoat.
        const mats = Array.isArray(obj.material)
          ? obj.material
          : obj.material
            ? [obj.material]
            : [];
        for (const raw of mats) {
          if (!(raw instanceof THREE.MeshStandardMaterial)) continue;
          raw.metalnessMap = null;
          raw.roughnessMap = null;
          raw.emissiveMap = null;
          raw.emissive.setHex(0x000000);
          raw.emissiveIntensity = 0;
          raw.color.set("#B5B9BE");
          raw.metalness = 0.78;
          raw.roughness = 0.24;
          raw.needsUpdate = true;
        }
        break;
      }
      case "Window1Mtl":
        obj.name = "Porsche991__window_glass";
        applyOemMaterial(obj, {
          color: "#151F28",
          metalness: 0.16,
          roughness: 0.04,
          clearcoat: 1.0,
          clearcoatRoughness: 0.02,
          transparent: true,
          opacity: 0.56,
          depthWrite: false,
          doubleSide: true,
        });
        obj.renderOrder = 2;
        break;
      case "Sw1Mtl":
        obj.name = "Cabin__991__interior_seats";
        applyOemMaterial(obj, {
          color: "#1B1D22",
          metalness: 0.03,
          roughness: 0.84,
          doubleSide: true,
        });
        break;
      case "Ca1Mtl":
        // Replaced in both Exterior & X-Ray modes by high-precision V3 Brembo 6-pot/4-pot calipers in `brakes-991.glb`
        obj.name = "Porsche991__brake_caliper";
        duplicatesToRemove.push(obj);
        break;
      case "Ri1Mtl":
        obj.name = `Porsche991__wheel_rim_${nextIndex("rim")}`;
        applyOemMaterial(obj, {
          color: "#A4ABB4",
          metalness: 0.88,
          roughness: 0.22,
          clearcoat: 0.55,
          clearcoatRoughness: 0.08,
        });
        break;
      case "T1Mtl":
        obj.name = "Porsche991__tire_set";
        applyOemMaterial(obj, {
          color: "#1C1E22",
          metalness: 0.03,
          roughness: 0.86,
        });
        break;
      case "R1Mtl":
        // Replaced in both Exterior & X-Ray modes by high-precision 340mm/330mm cross-drilled cast-iron rotors in `brakes-991.glb`
        obj.name = "Porsche991__brake_disc";
        duplicatesToRemove.push(obj);
        break;
      case "Meshesbody0241Mtl":
        obj.name = "Porsche991__rear_exhaust_trim";
        applyOemMaterial(obj, {
          color: "#4A525C",
          metalness: 0.88,
          roughness: 0.22,
          clearcoat: 0.30,
          clearcoatRoughness: 0.16,
        });
        break;
      case "Ln2Mtl":
        obj.name = "Porsche991__headlamp_front";
        applyOemMaterial(obj, {
          color: "#FFFFFF",
          metalness: 0.18,
          roughness: 0.08,
          clearcoat: 0.85,
          keepMap: true,
          keepEmissiveMap: true,
          emissive: "#F2F7FF",
          emissiveIntensity: 0.55,
          doubleSide: true,
        });
        break;
      case "Ln16Mtl":
        // Coincident 48-vert duplicate of Ln2Mtl (front LED DRL bar); remove to eliminate Z-fighting
        obj.name = "Porsche991__headlamp_drl";
        duplicatesToRemove.push(obj);
        break;
      case "Ln20Mtl": {
        const idx = nextIndex("tailRear");
        obj.name = `Porsche991__taillamp_rear_${idx}`;
        if (idx > 0) {
          // Coincident 5,017-vert duplicate of primary tail lamp mesh; remove to eliminate Z-fighting
          duplicatesToRemove.push(obj);
        } else {
          applyOemMaterial(obj, {
            color: "#A8050C",
            metalness: 0.14,
            roughness: 0.04,
            clearcoat: 1.0,
            clearcoatRoughness: 0.02,
            emissive: "#480105",
            emissiveIntensity: 0.42,
            doubleSide: true,
          });
        }
        break;
      }
      case "Ln5Mtl":
        // Coincident 5,017-vert scratch-map overlay duplicates over Ln20Mtl; remove to eliminate Z-fighting
        obj.name = `Porsche991__taillamp_lens_${nextIndex("tailLens")}`;
        duplicatesToRemove.push(obj);
        break;
      case "Ln15Mtl":
        // Replaced by the true 3D fluted chrome reverse reflector inside the tail lamp cavity
        obj.name = "Porsche991__detail_Ln15Mtl";
        duplicatesToRemove.push(obj);
        break;
      case "Meshesbody0181Mtl":
        obj.name = "Porsche991__detail_Meshesbody0181Mtl";
        applyOemMaterial(obj, {
          color: "#F2F7FC",
          metalness: 0.06,
          roughness: 0.015,
          clearcoat: 1.0,
          clearcoatRoughness: 0.01,
          transparent: true,
          opacity: 0.11,
          depthWrite: false,
          doubleSide: true,
        });
        break;
      case "R5Mtl":
        obj.name = "Porsche991__detail_R5Mtl";
        applyOemMaterial(obj, {
          color: "#5C646E",
          metalness: 0.96,
          roughness: 0.08,
          clearcoat: 0.85,
          clearcoatRoughness: 0.04,
          emissive: "#000000",
          emissiveIntensity: 0,
          doubleSide: true,
        });
        break;
      case "Ln3Mtl":
        obj.name = "Porsche991__detail_Ln3Mtl";
        applyOemMaterial(obj, {
          color: "#8C949E",
          metalness: 0.90,
          roughness: 0.16,
          clearcoat: 0.50,
          doubleSide: true,
        });
        break;
      case "M1Mtl":
        obj.name = "Porsche991__exterior_mirror_trim";
        applyOemMaterial(obj, {
          color: "#DCE0E6",
          metalness: 0.45,
          roughness: 0.34,
          keepMap: true,
          doubleSide: true,
        });
        break;
      case "Meshesbody0301Mtl":
        obj.name = "Porsche991__side_repeater";
        applyOemMaterial(obj, {
          color: "#F4F7FA",
          metalness: 0.22,
          roughness: 0.08,
          clearcoat: 0.85,
          keepMap: true,
          doubleSide: true,
        });
        break;
      case "Meshesbody0171Mtl":
        obj.name = "Porsche991__third_brake_lamp";
        applyOemMaterial(obj, {
          color: "#9E0810",
          metalness: 0.14,
          roughness: 0.06,
          clearcoat: 0.95,
          emissive: "#520206",
          emissiveIntensity: 0.35,
          transparent: true,
          opacity: 0.72,
          depthWrite: false,
          doubleSide: true,
        });
        break;
      case "Meshesbody0651Mtl":
        obj.name = "Porsche991__third_brake_lamp_1";
        applyOemMaterial(obj, {
          color: "#C80C16",
          metalness: 0.18,
          roughness: 0.10,
          emissive: "#7A040A",
          emissiveIntensity: 0.55,
        });
        break;
      case "Meshesbody0251Mtl":
        obj.name = "Porsche991__rear_reflector";
        applyOemMaterial(obj, {
          color: "#B00A14",
          metalness: 0.18,
          roughness: 0.08,
          clearcoat: 0.95,
          emissive: "#4A0306",
          emissiveIntensity: 0.30,
        });
        break;
      case "Meshesbody0791Mtl":
        obj.name = `Porsche991__exterior_trim_${nextIndex("extTrim")}`;
        applyOemMaterial(obj, {
          color: "#181A1E",
          metalness: 0.08,
          roughness: 0.46,
          doubleSide: true,
        });
        break;
      case "Meshesbody0661Mtl":
        // Original glTF alpha=0.2 clear glass cover over the rear bumper reflectors & plate lamps
        obj.name = "Porsche991__detail_Meshesbody0661Mtl";
        applyOemMaterial(obj, {
          color: "#EAF2FA",
          metalness: 0.08,
          roughness: 0.03,
          clearcoat: 1.0,
          clearcoatRoughness: 0.02,
          transparent: true,
          opacity: 0.16,
          depthWrite: false,
          doubleSide: true,
        });
        break;
      default: {
        const cleanMat = (matName || obj.name || "part").replace(/[^A-Za-z0-9_]/g, "_");
        obj.name = `Porsche991__detail_${cleanMat}`;
        applyOemMaterial(obj, {
          color: "#2A2E34",
          metalness: 0.25,
          roughness: 0.42,
          doubleSide: true,
        });
        break;
      }
    }
  });

  for (const dup of duplicatesToRemove) {
    dup.parent?.remove(dup);
    dup.geometry?.dispose();
    const mats = Array.isArray(dup.material)
      ? dup.material
      : dup.material
        ? [dup.material]
        : [];
    for (const m of mats) m.dispose();
  }

  bodyScene.updateMatrixWorld(true);
  const box = new THREE.Box3().setFromObject(bodyScene);
  const size = box.getSize(new THREE.Vector3());
  const lengthAxis = size.z > size.x ? size.z : Math.max(size.x, size.y, size.z);
  if (lengthAxis > 0.001) {
    const scaleFactor = 4.491 / lengthAxis;
    bodyScene.scale.multiplyScalar(scaleFactor);
    bodyScene.updateMatrixWorld(true);
    const box2 = new THREE.Box3().setFromObject(bodyScene);
    const center = box2.getCenter(new THREE.Vector3());
    bodyScene.position.set(-center.x, -box2.min.y, -center.z);
    bodyScene.updateMatrixWorld(true);
  }

  // Build the true 2-layer physical 991.1 rear LED tail lamps (transparent glossy ruby-red
  // outer polycarbonate shell with crystal-clear reverse window + real 3D recessed mirror-chrome
  // internal reflector bowl, stepped horizontal chrome fins, 10 chrome brake-LED cups, fluted
  // silver-chrome reverse trough, and 3D curved LED light-guide tubes), plus rear bumper prisms.
  const tailMeshesToUpgrade: THREE.Mesh[] = [];
  let r5MeshForCrest: THREE.Mesh | null = null;
  let ln3Mesh: THREE.Mesh | null = null;
  let frontGlassMesh: THREE.Mesh | null = null;
  let sideRepeaterMesh: THREE.Mesh | null = null;
  let extTrim0Mesh: THREE.Mesh | null = null;
  let extTrim1Mesh: THREE.Mesh | null = null;
  bodyScene.traverse((obj) => {
    if (!(obj instanceof THREE.Mesh)) return;
    if (obj.name === "Porsche991__taillamp_rear_0") {
      tailMeshesToUpgrade.push(obj);
    } else if (obj.name === "Porsche991__detail_R5Mtl") {
      r5MeshForCrest = obj;
    } else if (obj.name === "Porsche991__detail_Ln3Mtl") {
      ln3Mesh = obj;
    } else if (obj.name === "Porsche991__detail_Meshesbody0181Mtl") {
      // Keep Meshesbody0181Mtl strictly on front headlamps & front side markers (Z > 0) so rear tail lamps have
      // a single crystal-sharp transparent ruby outer lens with zero double-alpha sorting haze.
      keepOnlyFrontHeadlampGlass(obj);
      obj.renderOrder = 3;
      frontGlassMesh = obj;
    } else if (obj.name === "Porsche991__side_repeater") {
      sideRepeaterMesh = obj;
    } else if (obj.name === "Porsche991__exterior_trim_0") {
      // Strip the crude flat matte-black underbody placeholder board, 4 fake V-wishbone bars,
      // 4 fake vertical strut columns, and fake rear muffler box now replaced by full 991.1 BIW + chassis GLBs.
      stripUnderbodyPlaceholder991(obj);
      extTrim0Mesh = obj;
    } else if (obj.name === "Porsche991__exterior_trim_1") {
      extTrim1Mesh = obj;
    } else if (obj.name === "Porsche991__rear_exhaust_trim") {
      // Strip the duplicate exterior exhaust tip stubs (Y < 0.35) so real 2K PBR `pm991-exhaust` quad tips
      // render cleanly with zero Z-fighting, while preserving the rear "PORSCHE / 911 Carrera S" chrome badge.
      stripDuplicateExhaustTips991(obj);
    } else if (obj.name === "Cabin__991__interior_seats") {
      // Strip the 8 overlapping coarse cabin islands (steering wheel, column, L/R front seats,
      // shifter, mirror) while keeping the main cabin tub (upper dash pad, rear 2+2 deck & floor)
      // as a clean dark backdrop behind our HD 991.1 shared interior in Exterior mode.
      keepOnlyCabinTubBackdrop(obj);
    } else if (obj.name === "Porsche991__rear_reflector") {
      projectRearReflector991UVs(obj);
      const rTex = getRearReflector991Textures();
      if (rTex) {
        const prev = Array.isArray(obj.material) ? obj.material : obj.material ? [obj.material] : [];
        for (const m of prev) m.dispose();
        obj.material = new THREE.MeshPhysicalMaterial({
          name: "OEM_991_RearReflector_Prism",
          color: new THREE.Color("#FFFFFF"),
          map: rTex.map,
          bumpMap: rTex.bumpMap,
          bumpScale: 0.003,
          emissive: new THREE.Color("#4A0306"),
          emissiveIntensity: 0.22,
          metalness: 0.26,
          roughness: 0.14,
          clearcoat: 0.95,
          clearcoatRoughness: 0.03,
        });
        obj.userData.preserveGarageMaterial = true;
      }
    }
  });

  for (const tailMesh of tailMeshesToUpgrade) {
    buildTwoLayerTailLamp991(tailMesh);
  }
  if (extTrim1Mesh) {
    recessFrontDrlBumperPokeThrough991(extTrim1Mesh);
  }
  upgradeFrontHeadlampsAndDrl991({
    r5Mesh: r5MeshForCrest,
    ln3Mesh,
    extTrim0Mesh,
    extTrim1Mesh,
  });
  if (sideRepeaterMesh && frontGlassMesh) {
    buildTwoLayerSideRepeater991(sideRepeaterMesh, frontGlassMesh, extTrim1Mesh);
  }
  if (r5MeshForCrest) {
    buildHoodCrest991(r5MeshForCrest, bodyScene, opts?.onReady);
  }
  buildWheelCrestCapsAndCaliperLogos991(bodyScene, opts?.onReady);
}

type TailLampOuterTexSet = {
  map: THREE.CanvasTexture;
  bumpMap: THREE.CanvasTexture;
};

type TailLampInnerTexSet = {
  chromeBackingMap: THREE.CanvasTexture;
  chromeBackingBump: THREE.CanvasTexture;
  reverseFluteMap: THREE.CanvasTexture;
  reverseFluteBump: THREE.CanvasTexture;
};

let cachedTailOuterTex: TailLampOuterTexSet | null = null;
let cachedTailInnerTex: TailLampInnerTexSet | null = null;
let cachedReflector991Tex: { map: THREE.CanvasTexture; bumpMap: THREE.CanvasTexture } | null = null;
let cachedSideMarker991Tex: { map: THREE.CanvasTexture; bumpMap: THREE.CanvasTexture } | null = null;
let cachedHeadlampProj991Tex: THREE.CanvasTexture | null = null;
let cachedHeadlampCorner991Tex: { map: THREE.CanvasTexture; bumpMap: THREE.CanvasTexture } | null = null;

function makeCanvasTexture(
  canvas: HTMLCanvasElement,
  isColor: boolean,
): THREE.CanvasTexture {
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = isColor ? THREE.SRGBColorSpace : THREE.NoColorSpace;
  tex.wrapS = THREE.ClampToEdgeWrapping;
  tex.wrapT = THREE.ClampToEdgeWrapping;
  tex.anisotropy = 8;
  tex.needsUpdate = true;
  return tex;
}

/**
 * Surgically strip the crude flat black underbody placeholder board, 4 fake V-wishbone bars,
 * 4 fake vertical strut tubes, and fake rear muffler block from `Porsche991__exterior_trim_0`
 * (Object_20) so the real 11-assembly 991.1 steel-aluminum BIW + chassis is cleanly exposed underneath.
 */
function stripUnderbodyPlaceholder991(mesh: THREE.Mesh): void {
  const geo = mesh.geometry;
  const pos = geo.getAttribute("position");
  if (!pos) return;
  mesh.updateMatrixWorld(true);
  const mw = mesh.matrixWorld;
  const idx = geo.getIndex();
  const triCount = idx ? idx.count / 3 : pos.count / 3;
  const kept: number[] = [];

  const v0 = new THREE.Vector3();
  const v1 = new THREE.Vector3();
  const v2 = new THREE.Vector3();
  const e1 = new THREE.Vector3();
  const e2 = new THREE.Vector3();
  const nrm = new THREE.Vector3();

  for (let t = 0; t < triCount; t++) {
    const i0 = idx ? idx.getX(t * 3) : t * 3;
    const i1 = idx ? idx.getX(t * 3 + 1) : t * 3 + 1;
    const i2 = idx ? idx.getX(t * 3 + 2) : t * 3 + 2;
    v0.fromBufferAttribute(pos, i0).applyMatrix4(mw);
    v1.fromBufferAttribute(pos, i1).applyMatrix4(mw);
    v2.fromBufferAttribute(pos, i2).applyMatrix4(mw);

    const cx = (v0.x + v1.x + v2.x) / 3;
    const cz = (v0.z + v1.z + v2.z) / 3;
    const ax = Math.abs(cx);
    const yMin = Math.min(v0.y, v1.y, v2.y);
    const yMax = Math.max(v0.y, v1.y, v2.y);

    e1.subVectors(v1, v0);
    e2.subVectors(v2, v0);
    nrm.crossVectors(e1, e2);
    const nLen = nrm.length();
    const absNy = nLen > 1e-10 ? Math.abs(nrm.y) / nLen : 0;

    // 1. Flat horizontal underbody placeholder floorpan slab (Y < 0.285, |ny| > 0.50, inside side skirts & bumpers)
    const isUnderbodySlab =
      yMax < 0.285 && absNy > 0.50 && ax < 0.86 && cz > -2.06 && cz < 1.96;
    // 2. Four crude triangular V-wishbone placeholder bars at front & rear axle stations
    const isFakeVArm =
      ax >= 0.22 &&
      ax <= 0.65 &&
      yMax < 0.245 &&
      ((cz >= 1.10 && cz <= 1.40) || (cz >= -1.35 && cz <= -1.05));
    // 3. Four crude 6-tri vertical fake strut columns inside wheelhouses
    const isFakeStrut =
      ax >= 0.54 &&
      ax <= 0.63 &&
      yMin >= 0.15 &&
      yMax <= 0.50 &&
      ((cz >= 1.21 && cz <= 1.30) || (cz >= -1.24 && cz <= -1.15));
    // 4. Crude fake black rear muffler box & exhaust inner cones (replaced by real `pm991-exhaust`)
    const isFakeRearMuffler =
      ax < 0.61 && yMax < 0.435 && cz >= -2.21 && cz <= -1.80;

    if (isUnderbodySlab || isFakeVArm || isFakeStrut || isFakeRearMuffler) {
      continue;
    }
    kept.push(i0, i1, i2);
  }

  if (kept.length > 0 && kept.length < triCount * 3) {
    geo.setIndex(kept);
    geo.computeBoundingBox();
    geo.computeBoundingSphere();
  }
}

/**
 * Strip the duplicate quad exhaust tip stubs (Y < 0.35) from `Porsche991__rear_exhaust_trim`
 * (Object_18) so the full 2K PBR `pm991-exhaust` quad tailpipes render cleanly without Z-fighting,
 * while keeping the rear "PORSCHE / 911 Carrera S" chrome lettering (Y > 0.55) intact.
 */
function stripDuplicateExhaustTips991(mesh: THREE.Mesh): void {
  const geo = mesh.geometry;
  const pos = geo.getAttribute("position");
  if (!pos) return;
  mesh.updateMatrixWorld(true);
  const mw = mesh.matrixWorld;
  const idx = geo.getIndex();
  const triCount = idx ? idx.count / 3 : pos.count / 3;
  const kept: number[] = [];
  const v = new THREE.Vector3();

  for (let t = 0; t < triCount; t++) {
    const i0 = idx ? idx.getX(t * 3) : t * 3;
    const i1 = idx ? idx.getX(t * 3 + 1) : t * 3 + 1;
    const i2 = idx ? idx.getX(t * 3 + 2) : t * 3 + 2;
    const y0 = v.fromBufferAttribute(pos, i0).applyMatrix4(mw).y;
    const y1 = v.fromBufferAttribute(pos, i1).applyMatrix4(mw).y;
    const y2 = v.fromBufferAttribute(pos, i2).applyMatrix4(mw).y;
    if (Math.max(y0, y1, y2) < 0.36) continue;
    kept.push(i0, i1, i2);
  }

  if (kept.length > 0 && kept.length < triCount * 3) {
    geo.setIndex(kept);
    geo.computeBoundingBox();
    geo.computeBoundingSphere();
  }
}

/**
 * Keep only the main cabin-tub connected component (upper dash pad, rear 2+2 deck, cabin floor)
 * of the stock `Sw1Mtl` mesh, discarding the 8 separate coarse islands (coarse steering wheel,
 * steering column, L/R front seats, gear shifter, mirror) that overlap our HD shared interior.
 */
function keepOnlyCabinTubBackdrop(mesh: THREE.Mesh) {
  const src = mesh.geometry;
  const pos = src.getAttribute("position");
  const idx = src.getIndex();
  if (!pos || !idx) return;
  const arr = idx.array;
  const nVerts = pos.count;
  const keyMap = new Map<string, number>();
  const vId = new Int32Array(nVerts);
  let nv = 0;
  for (let i = 0; i < nVerts; i++) {
    const k = `${Math.round(pos.getX(i) * 500)},${Math.round(pos.getY(i) * 500)},${Math.round(pos.getZ(i) * 500)}`;
    let id = keyMap.get(k);
    if (id === undefined) {
      id = nv++;
      keyMap.set(k, id);
    }
    vId[i] = id;
  }
  const parent = Int32Array.from({ length: nv }, (_, i) => i);
  const find = (x: number): number => {
    let r = x;
    while (parent[r] !== r) r = parent[r];
    while (parent[x] !== r) {
      const nxt = parent[x];
      parent[x] = r;
      x = nxt;
    }
    return r;
  };
  const union = (a: number, b: number) => {
    const ra = find(a);
    const rb = find(b);
    if (ra !== rb) parent[ra] = rb;
  };
  for (let i = 0; i + 2 < arr.length; i += 3) {
    union(vId[arr[i]], vId[arr[i + 1]]);
    union(vId[arr[i + 1]], vId[arr[i + 2]]);
  }
  const counts = new Map<number, number>();
  let bestRoot = -1;
  let bestCount = 0;
  for (let i = 0; i + 2 < arr.length; i += 3) {
    const r = find(vId[arr[i]]);
    const c = (counts.get(r) ?? 0) + 1;
    counts.set(r, c);
    if (c > bestCount) {
      bestCount = c;
      bestRoot = r;
    }
  }
  if (bestRoot < 0) return;
  const kept: number[] = [];
  for (let i = 0; i + 2 < arr.length; i += 3) {
    if (find(vId[arr[i]]) === bestRoot) {
      kept.push(arr[i], arr[i + 1], arr[i + 2]);
    }
  }
  if (kept.length > 0 && kept.length < arr.length) {
    const cloned = src.clone();
    cloned.setIndex(kept);
    cloned.computeBoundingBox();
    cloned.computeBoundingSphere();
    mesh.geometry.dispose();
    mesh.geometry = cloned;
  }
}

/** Drop rear-lamp overlap faces (Z < 0) from Meshesbody0181Mtl, keeping front headlamp covers intact. */
function keepOnlyFrontHeadlampGlass(mesh: THREE.Mesh) {
  const src = mesh.geometry;
  const pos = src.getAttribute("position");
  if (!pos) return;
  const mw = mesh.matrixWorld;
  const v0 = new THREE.Vector3();
  const v1 = new THREE.Vector3();
  const v2 = new THREE.Vector3();
  const idx = src.getIndex();
  const kept: number[] = [];
  if (idx) {
    const arr = idx.array;
    for (let i = 0; i + 2 < arr.length; i += 3) {
      v0.fromBufferAttribute(pos, arr[i]).applyMatrix4(mw);
      v1.fromBufferAttribute(pos, arr[i + 1]).applyMatrix4(mw);
      v2.fromBufferAttribute(pos, arr[i + 2]).applyMatrix4(mw);
      if ((v0.z + v1.z + v2.z) > 0) kept.push(arr[i], arr[i + 1], arr[i + 2]);
    }
    if (kept.length !== arr.length) {
      const cloned = src.clone();
      cloned.setIndex(kept);
      cloned.computeBoundingSphere();
      mesh.geometry.dispose();
      mesh.geometry = cloned;
    }
  } else {
    for (let i = 0; i + 2 < pos.count; i += 3) {
      v0.fromBufferAttribute(pos, i).applyMatrix4(mw);
      v1.fromBufferAttribute(pos, i + 1).applyMatrix4(mw);
      v2.fromBufferAttribute(pos, i + 2).applyMatrix4(mw);
      if ((v0.z + v1.z + v2.z) > 0) kept.push(i, i + 1, i + 2);
    }
    if (kept.length !== pos.count) {
      const cloned = src.clone();
      cloned.setIndex(kept);
      cloned.computeBoundingSphere();
      mesh.geometry.dispose();
      mesh.geometry = cloned;
    }
  }
}

function tailLampYBounds(u: number): [number, number] {
  const yLo = 0.7150 + 0.0020 * u + 0.0215 * u * u;
  const yHi = 0.8090 - 0.0220 * u - 0.0215 * u * u;
  return [yLo, yHi];
}

/**
 * Upgrade the stock 991.1 tail lamp (`Ln20Mtl`) into a true physical 2-layer 3D optical unit:
 * - Outer layer (`tailMesh`, renderOrder 3): glossy transparent ruby-red polycarbonate shell
 *   with a crystal-clear un-tinted horizontal reverse/turn window & thin smoked-black gasket.
 * - Inner 3D structure (children of `tailMesh`, renderOrder 1..2):
 *   1) Curved mirror-chrome parabolic backing bowl + closed dark perimeter housing walls
 *   2) 4 real 3D stepped polished-chrome horizontal divider blades + inner corner chrome wall
 *   3) 10 real 3D recessed chrome brake-LED reflector cups + glowing ruby LED cores
 *   4) Real 3D fluted mirror-silver reverse/turn reflector trough behind the clear window
 *   5) Real 3D curved frosted luminous LED light-guide tubes (upper + inner corner + lower C-blade)
 */
function buildTwoLayerTailLamp991(tailMesh: THREE.Mesh) {
  const geo = tailMesh.geometry.clone();
  const pos = geo.getAttribute("position");
  if (!pos) return;
  const mw = tailMesh.matrixWorld;
  const invMW = mw.clone().invert();
  const n = pos.count;
  const vTmp = new THREE.Vector3();
  const angArr = new Float32Array(n);
  const yArr = new Float32Array(n);
  const rArr = new Float32Array(n);

  const X0 = 0.35;
  const Z0 = -1.60;
  let aMin = Infinity;
  let aMax = -Infinity;
  for (let i = 0; i < n; i++) {
    vTmp.fromBufferAttribute(pos, i).applyMatrix4(mw);
    const ax = Math.abs(vTmp.x);
    const ang = Math.atan2(vTmp.z - Z0, ax - X0);
    const r = Math.hypot(ax - X0, vTmp.z - Z0);
    angArr[i] = ang;
    yArr[i] = vTmp.y;
    rArr[i] = r;
    if (ang < aMin) aMin = ang;
    if (ang > aMax) aMax = ang;
  }

  const aSpan = Math.max(1e-4, aMax - aMin);
  const uvOut = new Float32Array(n * 2);

  // Build a smooth 16x9 inner-surface radius grid directly from Ln20Mtl's own vertices so every
  // internal 3D chrome feature sits at exact controlled depth behind the outer ruby shell.
  const GU = 16;
  const GV = 9;
  const rGrid = new Float32Array(GU * GV).fill(Infinity);
  for (let i = 0; i < n; i++) {
    const u = Math.max(0, Math.min(1, (angArr[i] - aMin) / aSpan));
    const [yLo, yHi] = tailLampYBounds(u);
    const v = Math.max(0, Math.min(1, (yArr[i] - yLo) / Math.max(0.015, yHi - yLo)));
    uvOut[i * 2] = u;
    uvOut[i * 2 + 1] = v;
    const iu = Math.min(GU - 1, Math.floor(u * GU));
    const iv = Math.min(GV - 1, Math.floor(v * GV));
    const cell = iv * GU + iu;
    if (rArr[i] < rGrid[cell]) rGrid[cell] = rArr[i];
  }

  // Fill any empty cells from nearest valid neighbors and apply 2 Gaussian smoothing passes
  for (let pass = 0; pass < 4; pass++) {
    for (let iv = 0; iv < GV; iv++) {
      for (let iu = 0; iu < GU; iu++) {
        const c = iv * GU + iu;
        if (Number.isFinite(rGrid[c])) continue;
        let sum = 0, cnt = 0;
        for (const [du, dv] of [[-1, 0], [1, 0], [0, -1], [0, 1]]) {
          const nu = iu + du, nv = iv + dv;
          if (nu >= 0 && nu < GU && nv >= 0 && nv < GV && Number.isFinite(rGrid[nv * GU + nu])) {
            sum += rGrid[nv * GU + nu];
            cnt++;
          }
        }
        if (cnt > 0) rGrid[c] = sum / cnt;
      }
    }
  }
  let smoothR = rGrid;
  for (let pass = 0; pass < 2; pass++) {
    const next = new Float32Array(GU * GV);
    for (let iv = 0; iv < GV; iv++) {
      for (let iu = 0; iu < GU; iu++) {
        let sum = 0, wt = 0;
        for (let dv = -1; dv <= 1; dv++) {
          for (let du = -1; du <= 1; du++) {
            const nu = Math.max(0, Math.min(GU - 1, iu + du));
            const nv = Math.max(0, Math.min(GV - 1, iv + dv));
            const w = (du === 0 ? 2 : 1) * (dv === 0 ? 2 : 1);
            sum += smoothR[nv * GU + nu] * w;
            wt += w;
          }
        }
        next[iv * GU + iu] = sum / wt;
      }
    }
    smoothR = next;
  }

  const sampleSurfaceR = (u: number, v: number): number => {
    const fu = Math.max(0, Math.min(1, u)) * (GU - 1);
    const fv = Math.max(0, Math.min(1, v)) * (GV - 1);
    const u0 = Math.floor(fu), u1 = Math.min(GU - 1, u0 + 1);
    const v0 = Math.floor(fv), v1 = Math.min(GV - 1, v0 + 1);
    const tu = fu - u0, tv = fv - v0;
    const r00 = smoothR[v0 * GU + u0], r10 = smoothR[v0 * GU + u1];
    const r01 = smoothR[v1 * GU + u0], r11 = smoothR[v1 * GU + u1];
    return (r00 * (1 - tu) + r10 * tu) * (1 - tv) + (r01 * (1 - tu) + r11 * tu) * tv;
  };

  // Map (side, u, v, depthMeters inward) -> local space of tailMesh
  const toLocal = (side: -1 | 1, u: number, v: number, depth: number): THREE.Vector3 => {
    const ang = aMin + u * aSpan;
    const [yLo, yHi] = tailLampYBounds(u);
    const y = yLo + v * (yHi - yLo);
    const r = sampleSurfaceR(u, v) - depth;
    const wx = side * (X0 + r * Math.cos(ang));
    const wz = Z0 + r * Math.sin(ang);
    return new THREE.Vector3(wx, y, wz).applyMatrix4(invMW);
  };

  // 1) Upgrade outer shell (tailMesh) into glossy TRANSPARENT RUBY-RED POLYCARBONATE LENS
  geo.setAttribute("uv", new THREE.BufferAttribute(uvOut, 2));
  tailMesh.geometry.dispose();
  tailMesh.geometry = geo;

  const outerTex = getTailLampOuterLensTextures();
  if (outerTex) {
    const prev = Array.isArray(tailMesh.material)
      ? tailMesh.material
      : tailMesh.material
        ? [tailMesh.material]
        : [];
    for (const m of prev) m.dispose();
    tailMesh.material = new THREE.MeshPhysicalMaterial({
      name: "OEM_991_TailLamp_RubyOuterLens",
      color: new THREE.Color("#FFFFFF"),
      map: outerTex.map,
      bumpMap: outerTex.bumpMap,
      bumpScale: 0.0018,
      metalness: 0.06,
      roughness: 0.03,
      clearcoat: 1.0,
      clearcoatRoughness: 0.015,
      envMapIntensity: 1.85,
      transparent: true,
      opacity: 1.0,
      depthWrite: false,
      side: THREE.DoubleSide,
    });
    tailMesh.renderOrder = 3;
    tailMesh.userData.preserveGarageMaterial = true;
  }

  // Helper to accumulate indexed quads/triangles into a clean BufferGeometry
  type GeoBuilder = {
    pos: number[];
    uv: number[];
    idx: number[];
    addQuad: (
      p0: THREE.Vector3,
      p1: THREE.Vector3,
      p2: THREE.Vector3,
      p3: THREE.Vector3,
      uv0?: [number, number],
      uv1?: [number, number],
      uv2?: [number, number],
      uv3?: [number, number],
    ) => void;
    build: () => THREE.BufferGeometry;
  };
  const makeBuilder = (): GeoBuilder => {
    const posArr: number[] = [];
    const uvArr: number[] = [];
    const idxArr: number[] = [];
    return {
      pos: posArr,
      uv: uvArr,
      idx: idxArr,
      addQuad(p0, p1, p2, p3, uv0 = [0, 0], uv1 = [1, 0], uv2 = [1, 1], uv3 = [0, 1]) {
        const base = posArr.length / 3;
        posArr.push(
          p0.x, p0.y, p0.z,
          p1.x, p1.y, p1.z,
          p2.x, p2.y, p2.z,
          p3.x, p3.y, p3.z,
        );
        uvArr.push(uv0[0], uv0[1], uv1[0], uv1[1], uv2[0], uv2[1], uv3[0], uv3[1]);
        idxArr.push(base, base + 1, base + 2, base, base + 2, base + 3);
      },
      build() {
        const g = new THREE.BufferGeometry();
        g.setAttribute("position", new THREE.Float32BufferAttribute(posArr, 3));
        g.setAttribute("uv", new THREE.Float32BufferAttribute(uvArr, 2));
        g.setIndex(idxArr);
        g.computeVertexNormals();
        return g;
      },
    };
  };

  // Build 5 real 3D internal optical structures symmetrically for Left (-1) and Right (+1)
  const backingB = makeBuilder(); // Deep curved mirror-chrome reflector bowl
  const housingB = makeBuilder(); // Satin-black closed perimeter side walls
  const chromeB = makeBuilder();  // 3D stepped mirror-chrome divider fins & 10 brake-LED reflector cups
  const reverseB = makeBuilder(); // 3D fluted silver-chrome reverse & turn reflector trough
  const ledTubeB = makeBuilder(); // 3D curved frosted LED light-guide blades & brake LED cores

  const addGridSheet = (
    b: GeoBuilder,
    side: -1 | 1,
    u0: number,
    u1: number,
    v0: number,
    v1: number,
    nu: number,
    nv: number,
    depthFn: (u: number, v: number) => number,
    uvMode: "global" | "local" = "global",
  ) => {
    for (let iu = 0; iu < nu; iu++) {
      const ua = u0 + ((u1 - u0) * iu) / nu;
      const ub = u0 + ((u1 - u0) * (iu + 1)) / nu;
      const lua = uvMode === "local" ? iu / nu : ua;
      const lub = uvMode === "local" ? (iu + 1) / nu : ub;
      for (let iv = 0; iv < nv; iv++) {
        const va = v0 + ((v1 - v0) * iv) / nv;
        const vb = v0 + ((v1 - v0) * (iv + 1)) / nv;
        const lva = uvMode === "local" ? iv / nv : va;
        const lvb = uvMode === "local" ? (iv + 1) / nv : vb;
        const p00 = toLocal(side, ua, va, depthFn(ua, va));
        const p10 = toLocal(side, ub, va, depthFn(ub, va));
        const p11 = toLocal(side, ub, vb, depthFn(ub, vb));
        const p01 = toLocal(side, ua, vb, depthFn(ua, vb));
        b.addQuad(p00, p10, p11, p01, [lua, lva], [lub, lva], [lub, lvb], [lua, lvb]);
      }
    }
  };

  // Extruded 3D box ribbon in (u, v, depth) space
  const addRibbonBox = (
    b: GeoBuilder,
    side: -1 | 1,
    u0: number,
    u1: number,
    v0: number,
    v1: number,
    dFront: number,
    dBack: number,
    nu: number,
  ) => {
    for (let iu = 0; iu < nu; iu++) {
      const ua = u0 + ((u1 - u0) * iu) / nu;
      const ub = u0 + ((u1 - u0) * (iu + 1)) / nu;
      const f00 = toLocal(side, ua, v0, dFront);
      const f10 = toLocal(side, ub, v0, dFront);
      const f11 = toLocal(side, ub, v1, dFront);
      const f01 = toLocal(side, ua, v1, dFront);
      const k00 = toLocal(side, ua, v0, dBack);
      const k10 = toLocal(side, ub, v0, dBack);
      const k11 = toLocal(side, ub, v1, dBack);
      const k01 = toLocal(side, ua, v1, dBack);
      // Front face, top bevel wall, bottom bevel wall
      b.addQuad(f00, f10, f11, f01, [ua, v0], [ub, v0], [ub, v1], [ua, v1]);
      b.addQuad(f01, f11, k11, k01);
      b.addQuad(k00, k10, f10, f00);
      if (iu === 0) b.addQuad(k00, f00, f01, k01);
      if (iu === nu - 1) b.addQuad(f10, k10, k11, f11);
    }
  };

  for (const side of [-1, 1] as const) {
    // A) Deep curved mirror-chrome parabolic backing reflector bowl (depth 20..25 mm)
    addGridSheet(
      backingB,
      side,
      0.015,
      0.985,
      0.03,
      0.97,
      26,
      10,
      (u, v) => {
        // Gentle parabolic dish deeper in the center chambers, curving forward near outer rim
        const edge = Math.min(u, 1 - u, v, 1 - v);
        const rimPull = edge < 0.08 ? (0.08 - edge) * 0.14 : 0;
        const dish = Math.sin(v * Math.PI) * 0.004;
        return Math.max(0.008, 0.022 + dish - rimPull);
      },
      "global",
    );

    // B) Closed satin-dark perimeter side walls bridging from depth 22 mm to 2.5 mm behind outer rim
    const wallU = 22;
    const wallV = 8;
    for (let i = 0; i < wallU; i++) {
      const ua = 0.015 + (0.97 * i) / wallU;
      const ub = 0.015 + (0.97 * (i + 1)) / wallU;
      // Top & bottom rim walls
      housingB.addQuad(
        toLocal(side, ua, 0.975, 0.003),
        toLocal(side, ub, 0.975, 0.003),
        toLocal(side, ub, 0.97, 0.021),
        toLocal(side, ua, 0.97, 0.021),
      );
      housingB.addQuad(
        toLocal(side, ua, 0.03, 0.021),
        toLocal(side, ub, 0.03, 0.021),
        toLocal(side, ub, 0.025, 0.003),
        toLocal(side, ua, 0.025, 0.003),
      );
    }
    for (let j = 0; j < wallV; j++) {
      const va = 0.025 + (0.95 * j) / wallV;
      const vb = 0.025 + (0.95 * (j + 1)) / wallV;
      // Inner trunk edge & outer fender tip rim walls
      housingB.addQuad(
        toLocal(side, 0.015, va, 0.021),
        toLocal(side, 0.015, vb, 0.021),
        toLocal(side, 0.012, vb, 0.003),
        toLocal(side, 0.012, va, 0.003),
      );
      housingB.addQuad(
        toLocal(side, 0.988, va, 0.003),
        toLocal(side, 0.988, vb, 0.003),
        toLocal(side, 0.985, vb, 0.021),
        toLocal(side, 0.985, va, 0.021),
      );
    }

    // C) 4 Real 3D Stepped Mirror-Chrome Horizontal Separator Blades + Inner Vertical Chrome Bezel
    // These project physically 15 mm forward toward the outer red glass to create real 3D parallax!
    addRibbonBox(chromeB, side, 0.085, 0.88, 0.785, 0.818, 0.006, 0.022, 18); // Below top LED blade
    addRibbonBox(chromeB, side, 0.085, 0.785, 0.602, 0.630, 0.0055, 0.021, 16); // Above reverse bar
    addRibbonBox(chromeB, side, 0.085, 0.785, 0.432, 0.460, 0.0055, 0.021, 16); // Below reverse bar
    addRibbonBox(chromeB, side, 0.085, 0.88, 0.185, 0.218, 0.006, 0.022, 18); // Above bottom LED blade
    // Vertical chrome divider separating inner LED turn from center chambers + outer chrome rib
    addRibbonBox(chromeB, side, 0.082, 0.105, 0.18, 0.82, 0.0065, 0.022, 2);
    addRibbonBox(chromeB, side, 0.768, 0.790, 0.43, 0.63, 0.0065, 0.021, 2);

    // D) 10 Real 3D Chrome Parabolic Brake-LED Reflector Cups + Glowing Red LED Cores (upper chamber)
    const numCups = 10;
    for (let c = 0; c < numCups; c++) {
      const cu0 = 0.115 + c * 0.062;
      const cu1 = cu0 + 0.050;
      const cv0 = 0.642;
      const cv1 = 0.772;
      // 4 angled parabolic chrome cup walls sloping inward from depth 8 mm to 20 mm
      const f00 = toLocal(side, cu0, cv0, 0.0085);
      const f10 = toLocal(side, cu1, cv0, 0.0085);
      const f11 = toLocal(side, cu1, cv1, 0.0085);
      const f01 = toLocal(side, cu0, cv1, 0.0085);
      const b00 = toLocal(side, cu0 + 0.009, cv0 + 0.022, 0.0195);
      const b10 = toLocal(side, cu1 - 0.009, cv0 + 0.022, 0.0195);
      const b11 = toLocal(side, cu1 - 0.009, cv1 - 0.022, 0.0195);
      const b01 = toLocal(side, cu0 + 0.009, cv1 - 0.022, 0.0195);
      chromeB.addQuad(f00, f10, b10, b00);
      chromeB.addQuad(f10, f11, b11, b10);
      chromeB.addQuad(f11, f01, b01, b11);
      chromeB.addQuad(f01, f00, b00, b01);
      // Raised glowing ruby LED emitter cube at center of each chrome reflector cup
      addRibbonBox(ledTubeB, side, cu0 + 0.014, cu1 - 0.014, cv0 + 0.036, cv1 - 0.036, 0.013, 0.019, 1);
    }

    // E) Real 3D Fluted Bright-Chrome Reverse & Turn-Signal Reflector Bar (behind clear outer window!)
    addGridSheet(
      reverseB,
      side,
      0.088,
      0.768,
      0.460,
      0.602,
      20,
      4,
      (_u, v) => {
        // Convex fluted crystal-chrome reflector bar sitting 9..13 mm inside the clear window
        const t = (v - 0.460) / (0.602 - 0.460);
        return 0.0095 + Math.abs(t - 0.5) * 0.007;
      },
      "local",
    );

    // F) Real 3D Curved Frosted Luminous LED Light-Guide Tubes (Upper + Inner Corner + Lower C/D-Blade)
    // Sitting physically 5.5 mm behind the transparent ruby lens & 15 mm ahead of the chrome backing!
    addRibbonBox(ledTubeB, side, 0.042, 0.925, 0.855, 0.935, 0.0055, 0.0115, 22); // Upper sweeping blade
    addRibbonBox(ledTubeB, side, 0.042, 0.930, 0.068, 0.148, 0.0055, 0.0115, 22); // Lower sweeping blade
    addRibbonBox(ledTubeB, side, 0.036, 0.080, 0.095, 0.905, 0.0055, 0.0115, 3);  // Inner vertical C-bend
  }

  const innerTex = getTailLampInnerChromeTextures();
  const addChildPart = (
    geometry: THREE.BufferGeometry,
    material: THREE.Material,
    renderOrder: number,
  ) => {
    const child = new THREE.Mesh(geometry, material);
    child.name = "Porsche991__taillamp_rear_0";
    child.renderOrder = renderOrder;
    child.userData.preserveGarageMaterial = true;
    tailMesh.add(child);
  };

  addChildPart(
    backingB.build(),
    new THREE.MeshPhysicalMaterial({
      name: "OEM_991_TailLamp_ChromeBacking",
      color: new THREE.Color("#E8EEF6"),
      map: innerTex?.chromeBackingMap ?? null,
      bumpMap: innerTex?.chromeBackingBump ?? null,
      bumpScale: 0.004,
      metalness: 0.96,
      roughness: 0.12,
      clearcoat: 0.55,
      clearcoatRoughness: 0.05,
      envMapIntensity: 1.75,
      side: THREE.DoubleSide,
    }),
    1,
  );

  addChildPart(
    housingB.build(),
    new THREE.MeshStandardMaterial({
      name: "OEM_991_TailLamp_DarkHousing",
      color: new THREE.Color("#141518"),
      metalness: 0.15,
      roughness: 0.55,
      side: THREE.DoubleSide,
    }),
    1,
  );

  addChildPart(
    chromeB.build(),
    new THREE.MeshPhysicalMaterial({
      name: "OEM_991_TailLamp_MirrorChromeStructure",
      color: new THREE.Color("#F4F8FD"),
      metalness: 0.98,
      roughness: 0.055,
      clearcoat: 0.7,
      clearcoatRoughness: 0.03,
      envMapIntensity: 2.1,
      side: THREE.DoubleSide,
    }),
    1,
  );

  addChildPart(
    reverseB.build(),
    new THREE.MeshPhysicalMaterial({
      name: "OEM_991_TailLamp_ChromeReverseBar",
      color: new THREE.Color("#FFFFFF"),
      map: innerTex?.reverseFluteMap ?? null,
      bumpMap: innerTex?.reverseFluteBump ?? null,
      bumpScale: 0.0045,
      emissive: new THREE.Color("#2C323B"),
      emissiveIntensity: 0.35,
      metalness: 0.88,
      roughness: 0.14,
      clearcoat: 0.7,
      clearcoatRoughness: 0.04,
      envMapIntensity: 1.85,
      side: THREE.DoubleSide,
    }),
    1,
  );

  addChildPart(
    ledTubeB.build(),
    new THREE.MeshPhysicalMaterial({
      name: "OEM_991_TailLamp_LedLightGuides",
      color: new THREE.Color("#FF3844"),
      emissive: new THREE.Color("#D8101C"),
      emissiveIntensity: 0.78,
      metalness: 0.14,
      roughness: 0.16,
      clearcoat: 0.9,
      clearcoatRoughness: 0.04,
      side: THREE.DoubleSide,
    }),
    2,
  );
}

/**
 * Recess the stray protruding inner-duct vertices of `Porsche991__exterior_trim_1` (`Object_21`)
 * that poke 2.5–8 mm out through the painted front bumper skin (`11Mtl`) immediately below the
 * outer corner of the left/right front DRL housings (|X| 0.735..0.820, Y 0.390..0.450, Z 1.915..2.012).
 */
function recessFrontDrlBumperPokeThrough991(trimMesh: THREE.Mesh): void {
  const geo = trimMesh.geometry;
  const pos = geo.getAttribute("position");
  if (!pos) return;
  trimMesh.updateMatrixWorld(true);
  const mw = trimMesh.matrixWorld;
  const invMW = mw.clone().invert();
  const v = new THREE.Vector3();
  let modified = false;

  for (let i = 0; i < pos.count; i++) {
    v.fromBufferAttribute(pos, i).applyMatrix4(mw);
    const ax = Math.abs(v.x);
    if (ax >= 0.735 && ax <= 0.822 && v.y >= 0.388 && v.y <= 0.451 && v.z >= 1.912 && v.z <= 2.014) {
      const sgn = v.x >= 0 ? 1 : -1;
      v.x -= sgn * 0.013;
      v.z -= 0.006;
      v.applyMatrix4(invMW);
      pos.setXYZ(i, v.x, v.y, v.z);
      modified = true;
    }
  }
  if (modified) {
    pos.needsUpdate = true;
    geo.computeVertexNormals();
    geo.computeBoundingBox();
    geo.computeBoundingSphere();
  }
}

/**
 * Compactly extract a subset of triangles from a source BufferGeometry, preserving original CAD
 * vertex positions, smooth normals, and UVs bit-for-bit. Optionally mirrors vertices across X = 0
 * in normalized world space (with winding flip) when repairing unilateral CAD omissions.
 */
function extractIndexedSubGeometry(
  srcGeo: THREE.BufferGeometry,
  triIndices: number[],
  options?: {
    mirrorWorldX?: { mw: THREE.Matrix4; invMW: THREE.Matrix4 };
    vertexColorFn?: (worldPos: THREE.Vector3) => [number, number, number];
    mw?: THREE.Matrix4;
  },
): THREE.BufferGeometry | null {
  if (triIndices.length === 0) return null;
  const srcPos = srcGeo.getAttribute("position");
  if (!srcPos) return null;
  const srcNorm = srcGeo.getAttribute("normal");
  const srcUv = srcGeo.getAttribute("uv");

  const remap = new Map<number, number>();
  const newPos: number[] = [];
  const newNorm: number[] = [];
  const newUv: number[] = [];
  const newColor: number[] = [];
  const newIdx: number[] = [];

  const vTmp = new THREE.Vector3();
  const nTmp = new THREE.Vector3();
  const mirror = options?.mirrorWorldX;
  const colorFn = options?.vertexColorFn;
  const mw = options?.mw ?? mirror?.mw;
  const nMat = mirror ? new THREE.Matrix3().getNormalMatrix(mirror.mw) : null;
  const invNMat = mirror ? new THREE.Matrix3().getNormalMatrix(mirror.invMW) : null;

  const getVert = (origIdx: number): number => {
    const existing = remap.get(origIdx);
    if (existing !== undefined) return existing;
    const nextId = remap.size;
    remap.set(origIdx, nextId);

    vTmp.fromBufferAttribute(srcPos, origIdx);
    let wPos: THREE.Vector3 | null = null;
    if (mw) {
      wPos = vTmp.clone().applyMatrix4(mw);
    }
    if (mirror && wPos) {
      wPos.x = -wPos.x;
      vTmp.copy(wPos).applyMatrix4(mirror.invMW);
    }
    newPos.push(vTmp.x, vTmp.y, vTmp.z);

    if (srcNorm) {
      nTmp.fromBufferAttribute(srcNorm, origIdx);
      if (mirror && nMat && invNMat) {
        nTmp.applyMatrix3(nMat).normalize();
        nTmp.x = -nTmp.x;
        nTmp.applyMatrix3(invNMat).normalize();
      }
      newNorm.push(nTmp.x, nTmp.y, nTmp.z);
    }
    if (srcUv) {
      newUv.push(srcUv.getX(origIdx), srcUv.getY(origIdx));
    }
    if (colorFn && wPos) {
      const [r, g, b] = colorFn(wPos);
      newColor.push(r, g, b);
    }
    return nextId;
  };

  for (let k = 0; k + 2 < triIndices.length; k += 3) {
    const a = getVert(triIndices[k]!);
    const b = getVert(triIndices[k + 1]!);
    const c = getVert(triIndices[k + 2]!);
    if (mirror) {
      newIdx.push(a, c, b);
    } else {
      newIdx.push(a, b, c);
    }
  }

  const out = new THREE.BufferGeometry();
  out.setAttribute("position", new THREE.Float32BufferAttribute(newPos, 3));
  if (srcNorm) {
    out.setAttribute("normal", new THREE.Float32BufferAttribute(newNorm, 3));
  }
  if (srcUv) {
    out.setAttribute("uv", new THREE.Float32BufferAttribute(newUv, 2));
  }
  if (colorFn && newColor.length > 0) {
    out.setAttribute("color", new THREE.Float32BufferAttribute(newColor, 3));
  }
  out.setIndex(newIdx);
  if (!srcNorm) out.computeVertexNormals();
  out.computeBoundingBox();
  out.computeBoundingSphere();
  return out;
}

/** Optical Bi-Xenon ellipsoid projector glass lens texture (deep sapphire-obsidian iris + cool Xenon edge Fresnel). */
function getHeadlampProjectorLens991Texture(): THREE.CanvasTexture | null {
  if (cachedHeadlampProj991Tex) return cachedHeadlampProj991Tex;
  if (typeof document === "undefined") return null;

  const S = 512;
  const c = document.createElement("canvas");
  c.width = S;
  c.height = S;
  const g = c.getContext("2d");
  if (!g) return null;

  const cx = S * 0.5;
  const cy = S * 0.5;
  const rad = g.createRadialGradient(cx - 18, cy - 22, 12, cx, cy, S * 0.5);
  rad.addColorStop(0.0, "#243040");
  rad.addColorStop(0.24, "#101620");
  rad.addColorStop(0.62, "#090D14");
  rad.addColorStop(0.84, "#1C2A3C");
  rad.addColorStop(0.94, "#7498C2");
  rad.addColorStop(1.0, "#C4DCF4");
  g.fillStyle = rad;
  g.fillRect(0, 0, S, S);

  // Subtle concentric Fresnel micro-rings inside the convex Bi-Xenon glass optic
  for (let r = 44; r < S * 0.46; r += 14) {
    g.strokeStyle = "rgba(180, 212, 245, 0.08)";
    g.lineWidth = 1.5;
    g.beginPath();
    g.arc(cx, cy, r, 0, Math.PI * 2);
    g.stroke();
  }
  // Subtle internal optical shutter horizon & soft Xenon glare spot
  const spot = g.createRadialGradient(cx - 32, cy - 36, 4, cx - 32, cy - 36, 72);
  spot.addColorStop(0.0, "rgba(220, 238, 255, 0.34)");
  spot.addColorStop(1.0, "rgba(220, 238, 255, 0.0)");
  g.fillStyle = spot;
  g.beginPath();
  g.arc(cx - 32, cy - 36, 72, 0, Math.PI * 2);
  g.fill();

  cachedHeadlampProj991Tex = makeCanvasTexture(c, true);
  return cachedHeadlampProj991Tex;
}

/** Fine vertical fluted mirror-chrome parabolic reflector texture for the lower cornering/high-beam bowl. */
function getHeadlampCornerReflector991Textures(): {
  map: THREE.CanvasTexture;
  bumpMap: THREE.CanvasTexture;
} | null {
  if (cachedHeadlampCorner991Tex) return cachedHeadlampCorner991Tex;
  if (typeof document === "undefined") return null;

  const W = 512;
  const H = 256;
  const cDiff = document.createElement("canvas");
  cDiff.width = W;
  cDiff.height = H;
  const cBump = document.createElement("canvas");
  cBump.width = W;
  cBump.height = H;
  const gd = cDiff.getContext("2d");
  const gb = cBump.getContext("2d");
  if (!gd || !gb) return null;

  const grad = gd.createLinearGradient(0, 0, 0, H);
  grad.addColorStop(0.0, "#707C8A");
  grad.addColorStop(0.28, "#DCE4EE");
  grad.addColorStop(0.55, "#F6FAFF");
  grad.addColorStop(0.85, "#B0BCCB");
  grad.addColorStop(1.0, "#56606E");
  gd.fillStyle = grad;
  gd.fillRect(0, 0, W, H);

  gb.fillStyle = "#808080";
  gb.fillRect(0, 0, W, H);

  // Fine stepped radial/vertical chrome parabolic reflector flutes (matching OEM 991.1 Image_2 half-moon)
  for (let x = 0; x < W; x += 12) {
    const fGrad = gd.createLinearGradient(x, 0, x + 12, 0);
    fGrad.addColorStop(0.0, "rgba(255, 255, 255, 0.45)");
    fGrad.addColorStop(0.45, "rgba(220, 232, 245, 0.15)");
    fGrad.addColorStop(0.82, "rgba(42, 50, 62, 0.35)");
    fGrad.addColorStop(1.0, "rgba(255, 255, 255, 0.30)");
    gd.fillStyle = fGrad;
    gd.fillRect(x, 0, 12, H);

    const bGrad = gb.createLinearGradient(x, 0, x + 12, 0);
    bGrad.addColorStop(0.0, "#E4E4E4");
    bGrad.addColorStop(0.5, "#9A9A9A");
    bGrad.addColorStop(0.85, "#363636");
    bGrad.addColorStop(1.0, "#E4E4E4");
    gb.fillStyle = bGrad;
    gb.fillRect(x, 0, 12, H);
  }
  // Subtle curved horizontal parabolic step ridge
  gd.fillStyle = "rgba(255, 255, 255, 0.35)";
  gd.fillRect(0, Math.round(H * 0.48), W, 4);

  cachedHeadlampCorner991Tex = {
    map: makeCanvasTexture(cDiff, true),
    bumpMap: makeCanvasTexture(cBump, false),
  };
  return cachedHeadlampCorner991Tex;
}

/**
 * Unlock the 34,000+ polygons of native factory CAD 2013 Porsche 991.1 Carrera S Bi-Xenon PDLS
 * headlamp modeling & front bumper DRL chrome blades that were previously flattened into matte black:
 * 1) Strip Z-fighting duplicate headlamp faces from `Object_23` (`R5Mtl`), keeping hood crest intact
 * 2) Split `Object_14` (`Ln3Mtl`) into sapphire optical convex Bi-Xenon glass eyeballs + fluted chrome cornering bowls
 * 3) Split `Object_21` (`exterior_trim_1`) headlamp CAD islands into mirror-chrome 4-notch projector barrel,
 *    mirror-chrome lower cornering surround & central bulb cap (mirrored to Right -X to repair GLB asymmetry),
 *    two-tone chrome/titanium-gunmetal sculpted outer teardrop shroud, and polished OEM chrome washer nozzle caps
 * 4) Split `Object_20` (`exterior_trim_0`) front DRL housing into gleaming lower mirror-chrome blade + smoked-chrome upper optic
 */
function upgradeFrontHeadlampsAndDrl991(refs: {
  r5Mesh: THREE.Mesh | null;
  ln3Mesh: THREE.Mesh | null;
  extTrim0Mesh: THREE.Mesh | null;
  extTrim1Mesh: THREE.Mesh | null;
}): void {
  const v0 = new THREE.Vector3();
  const v1 = new THREE.Vector3();
  const v2 = new THREE.Vector3();

  // 1) Strip coincident duplicate front headlamp faces from R5Mtl (`Object_23`) that Z-fought over Ln3Mtl
  if (refs.r5Mesh) {
    const mesh = refs.r5Mesh;
    mesh.updateMatrixWorld(true);
    const geo = mesh.geometry;
    const pos = geo.getAttribute("position");
    const idx = geo.getIndex();
    if (pos) {
      const mw = mesh.matrixWorld;
      const triCount = idx ? idx.count / 3 : pos.count / 3;
      const kept: number[] = [];
      for (let t = 0; t < triCount; t++) {
        const i0 = idx ? idx.getX(t * 3) : t * 3;
        const i1 = idx ? idx.getX(t * 3 + 1) : t * 3 + 1;
        const i2 = idx ? idx.getX(t * 3 + 2) : t * 3 + 2;
        v0.fromBufferAttribute(pos, i0).applyMatrix4(mw);
        v1.fromBufferAttribute(pos, i1).applyMatrix4(mw);
        v2.fromBufferAttribute(pos, i2).applyMatrix4(mw);
        const cx = (v0.x + v1.x + v2.x) / 3;
        const cz = (v0.z + v1.z + v2.z) / 3;
        if (Math.abs(cx) > 0.40 && cz > 1.40) continue;
        kept.push(i0, i1, i2);
      }
      if (kept.length < triCount * 3) {
        geo.setIndex(kept);
        geo.computeBoundingBox();
        geo.computeBoundingSphere();
      }
    }
  }

  // 2) Split `Ln3Mtl` (`Object_14`) front headlamp lenses -> Bi-Xenon convex glass dome + fluted chrome cornering reflector
  if (refs.ln3Mesh) {
    const mesh = refs.ln3Mesh;
    mesh.updateMatrixWorld(true);
    const geo = mesh.geometry;
    const pos = geo.getAttribute("position");
    const idx = geo.getIndex();
    if (pos) {
      const mw = mesh.matrixWorld;
      const triCount = idx ? idx.count / 3 : pos.count / 3;
      const kept: number[] = [];
      const upperProjTris: number[] = [];
      const lowerCornerTris: number[] = [];

      for (let t = 0; t < triCount; t++) {
        const i0 = idx ? idx.getX(t * 3) : t * 3;
        const i1 = idx ? idx.getX(t * 3 + 1) : t * 3 + 1;
        const i2 = idx ? idx.getX(t * 3 + 2) : t * 3 + 2;
        v0.fromBufferAttribute(pos, i0).applyMatrix4(mw);
        v1.fromBufferAttribute(pos, i1).applyMatrix4(mw);
        v2.fromBufferAttribute(pos, i2).applyMatrix4(mw);
        const cx = (v0.x + v1.x + v2.x) / 3;
        const cy = (v0.y + v1.y + v2.y) / 3;
        const cz = (v0.z + v1.z + v2.z) / 3;
        if (Math.abs(cx) > 0.40 && cz > 1.40) {
          if (cy > 0.70) upperProjTris.push(i0, i1, i2);
          else lowerCornerTris.push(i0, i1, i2);
        } else {
          kept.push(i0, i1, i2);
        }
      }

      if (upperProjTris.length > 0 || lowerCornerTris.length > 0) {
        geo.setIndex(kept);
        geo.computeBoundingBox();
        geo.computeBoundingSphere();
      }

      const projGeo = extractIndexedSubGeometry(geo, upperProjTris);
      if (projGeo) {
        // Project clean radial optical UVs centered on each side's Bi-Xenon projector sphere (|X|=0.690, Y=0.753)
        const pPos = projGeo.getAttribute("position");
        const uvArr = new Float32Array(pPos.count * 2);
        for (let i = 0; i < pPos.count; i++) {
          v0.fromBufferAttribute(pPos, i).applyMatrix4(mw);
          const u = 0.5 + (Math.abs(v0.x) - 0.6905) / 0.072;
          const v = 0.5 + (v0.y - 0.7535) / 0.072;
          uvArr[i * 2] = Math.max(0, Math.min(1, u));
          uvArr[i * 2 + 1] = Math.max(0, Math.min(1, v));
        }
        projGeo.setAttribute("uv", new THREE.BufferAttribute(uvArr, 2));
        const projMesh = new THREE.Mesh(
          projGeo,
          new THREE.MeshPhysicalMaterial({
            name: "OEM_991_BiXenon_ProjectorGlassLens",
            color: new THREE.Color("#FFFFFF"),
            map: getHeadlampProjectorLens991Texture(),
            metalness: 0.12,
            roughness: 0.012,
            clearcoat: 1.0,
            clearcoatRoughness: 0.01,
            envMapIntensity: 2.8,
            side: THREE.DoubleSide,
          }),
        );
        projMesh.name = "Porsche991__headlamp_front";
        projMesh.renderOrder = 2;
        projMesh.userData.preserveGarageMaterial = true;
        mesh.add(projMesh);
      }

      const cornerGeo = extractIndexedSubGeometry(geo, lowerCornerTris);
      if (cornerGeo) {
        const cPos = cornerGeo.getAttribute("position");
        const uvArr = new Float32Array(cPos.count * 2);
        for (let i = 0; i < cPos.count; i++) {
          v0.fromBufferAttribute(cPos, i).applyMatrix4(mw);
          const u = (Math.abs(v0.x) - 0.620) / 0.140;
          const v = (v0.y - 0.643) / 0.045;
          uvArr[i * 2] = Math.max(0, Math.min(1, u));
          uvArr[i * 2 + 1] = Math.max(0, Math.min(1, v));
        }
        cornerGeo.setAttribute("uv", new THREE.BufferAttribute(uvArr, 2));
        const cTex = getHeadlampCornerReflector991Textures();
        const cornerMesh = new THREE.Mesh(
          cornerGeo,
          new THREE.MeshPhysicalMaterial({
            name: "OEM_991_BiXenon_CorneringChromeReflector",
            color: new THREE.Color("#EFF4FA"),
            map: cTex?.map ?? null,
            bumpMap: cTex?.bumpMap ?? null,
            bumpScale: 0.0028,
            metalness: 0.96,
            roughness: 0.06,
            clearcoat: 0.85,
            clearcoatRoughness: 0.03,
            envMapIntensity: 2.35,
            side: THREE.DoubleSide,
          }),
        );
        cornerMesh.name = "Porsche991__headlamp_front";
        cornerMesh.renderOrder = 1;
        cornerMesh.userData.preserveGarageMaterial = true;
        mesh.add(cornerMesh);
      }
    }
  }

  // 3) Split `Object_21` (`exterior_trim_1`) native 34,000-poly Bi-Xenon PDLS headlamp CAD islands
  if (refs.extTrim1Mesh) {
    const mesh = refs.extTrim1Mesh;
    mesh.updateMatrixWorld(true);
    const geo = mesh.geometry;
    const pos = geo.getAttribute("position");
    const idx = geo.getIndex();
    if (pos) {
      const mw = mesh.matrixWorld;
      const invMW = mw.clone().invert();
      const triCount = idx ? idx.count / 3 : pos.count / 3;
      const kept: number[] = [];
      const washerTris: number[] = [];
      const projChromeTris: number[] = [];
      const cornerChromeTris: number[] = [];
      const leftBulbCapTris: number[] = [];
      const shroudTris: number[] = [];

      for (let t = 0; t < triCount; t++) {
        const i0 = idx ? idx.getX(t * 3) : t * 3;
        const i1 = idx ? idx.getX(t * 3 + 1) : t * 3 + 1;
        const i2 = idx ? idx.getX(t * 3 + 2) : t * 3 + 2;
        v0.fromBufferAttribute(pos, i0).applyMatrix4(mw);
        v1.fromBufferAttribute(pos, i1).applyMatrix4(mw);
        v2.fromBufferAttribute(pos, i2).applyMatrix4(mw);
        const cx = (v0.x + v1.x + v2.x) / 3;
        const cy = (v0.y + v1.y + v2.y) / 3;
        const cz = (v0.z + v1.z + v2.z) / 3;
        const ax = Math.abs(cx);

        // A) Headlamp washer jet chrome caps sitting on bumper ahead of headlamps
        if (ax >= 0.628 && ax <= 0.658 && cy >= 0.602 && cy <= 0.628 && cz >= 1.952 && cz <= 1.980) {
          washerTris.push(i0, i1, i2);
          continue;
        }

        // B) Main 12,368-poly 4-notch Bi-Xenon projector chrome barrel & bezel ring
        if (ax >= 0.631 && ax <= 0.758 && cy >= 0.700 && cy <= 0.819 && cz >= 1.582 && cz <= 1.702) {
          projChromeTris.push(i0, i1, i2);
          continue;
        }

        // C) Lower cornering light chrome bezel ring & central bulb shield cap
        if (ax >= 0.621 && ax <= 0.756 && cy >= 0.632 && cy <= 0.691 && cz >= 1.687 && cz <= 1.753) {
          cornerChromeTris.push(i0, i1, i2);
          // Capture Left (+X) central bulb shield cap to mirror onto Right (-X) where source GLB omitted it
          if (cx >= 0.677 && cx <= 0.713 && cy >= 0.644 && cy <= 0.679 && cz >= 1.688 && cz <= 1.731) {
            leftBulbCapTris.push(i0, i1, i2);
          }
          continue;
        }

        // D) Sculpted outer teardrop headlamp shroud bowl & curved horizontal bridge brow
        //    Keep outermost dark perimeter gasket (#6 at very rear rim) dark satin black via vertex colors.
        if (ax >= 0.548 && ax <= 0.818 && cy >= 0.614 && cy <= 0.852 && cz >= 1.560 && cz <= 1.915) {
          shroudTris.push(i0, i1, i2);
          continue;
        }

        kept.push(i0, i1, i2);
      }

      if (kept.length < triCount * 3) {
        geo.setIndex(kept);
        geo.computeBoundingBox();
        geo.computeBoundingSphere();
      }

      const chromeMat = new THREE.MeshPhysicalMaterial({
        name: "OEM_991_BiXenon_MirrorChrome",
        color: new THREE.Color("#F0F5FC"),
        metalness: 0.98,
        roughness: 0.045,
        clearcoat: 0.90,
        clearcoatRoughness: 0.02,
        envMapIntensity: 2.4,
        side: THREE.DoubleSide,
      });

      const addSub = (subGeo: THREE.BufferGeometry | null, mat: THREE.Material, name: string, ro = 1) => {
        if (!subGeo) return;
        const m = new THREE.Mesh(subGeo, mat);
        m.name = name;
        m.renderOrder = ro;
        m.userData.preserveGarageMaterial = true;
        mesh.add(m);
      };

      addSub(extractIndexedSubGeometry(geo, washerTris), chromeMat, "Porsche991__headlamp_front", 1);
      addSub(extractIndexedSubGeometry(geo, projChromeTris), chromeMat, "Porsche991__headlamp_front", 1);
      addSub(extractIndexedSubGeometry(geo, cornerChromeTris), chromeMat, "Porsche991__headlamp_front", 1);
      addSub(
        extractIndexedSubGeometry(geo, leftBulbCapTris, { mirrorWorldX: { mw, invMW } }),
        chromeMat,
        "Porsche991__headlamp_front",
        1,
      );

      // Authentic 2013 Porsche 991.1 Carrera S Bi-Xenon PDLS two-tone shroud (matched to real car photo):
      // crisp dark rubber outer gasket + bright silver-chrome outer oval ring & horizontal bridge brow
      // framing a deep glossy dark-titanium inner recess so the 4-notch chrome projector barrel pops!
      const shroudGeo = extractIndexedSubGeometry(geo, shroudTris, {
        mw,
        vertexColorFn: (wp) => {
          const ax = Math.abs(wp.x);
          // Distance from main upper Bi-Xenon projector center (|X|=0.692, Y=0.754, Z=1.655)
          const dProj = Math.hypot((ax - 0.692) * 1.02, (wp.y - 0.754) * 1.05, (wp.z - 1.655) * 1.35);
          // Normalized teardrop ellipse distance around headlamp center (|X|=0.684, Y=0.728)
          const dRim = Math.hypot((ax - 0.684) / 0.118, (wp.y - 0.728) / 0.108);
          // Bright chrome horizontal curved bridge brow separating upper projector and lower cornering bowl
          const onBridge = wp.y >= 0.684 && wp.y <= 0.716 && wp.z >= 1.702 && wp.z <= 1.805;

          let tBright = 0.20;
          if (dRim > 0.945) {
            // Crisp dark satin rubber perimeter headlamp seal hugging painted fender
            tBright = 0.08;
          } else if (dRim > 0.84) {
            // Gleaming outer oval chrome trim ring framing the teardrop headlamp
            const ringBlend = Math.sin(Math.PI * Math.min(1, (dRim - 0.84) / 0.105));
            tBright = 0.24 + ringBlend * 0.68;
          } else if (onBridge) {
            // Bright polished chrome horizontal curved brow accent
            tBright = 0.88;
          } else if (dProj < 0.105) {
            // Deep glossy dark-titanium shadow cavity surrounding the 4-notch chrome projector barrel
            tBright = 0.10;
          } else if (wp.z > 1.805) {
            // Subtle satin titanium-silver shimmer along forward lower bowl lip
            const fwd = Math.min(1, (wp.z - 1.805) / 0.075);
            tBright = 0.18 + fwd * 0.34;
          } else {
            // Recessed inner titanium-gunmetal housing dish
            const blend = Math.max(0, Math.min(1, (dProj - 0.105) / 0.065));
            tBright = 0.10 + blend * 0.16;
          }
          return [tBright * 0.94, tBright * 0.97, Math.min(1, tBright * 1.03)];
        },
      });
      addSub(
        shroudGeo,
        new THREE.MeshPhysicalMaterial({
          name: "OEM_991_BiXenon_TwoToneShroud",
          color: new THREE.Color("#FFFFFF"),
          vertexColors: true,
          metalness: 0.92,
          roughness: 0.12,
          clearcoat: 0.90,
          clearcoatRoughness: 0.025,
          envMapIntensity: 2.1,
          side: THREE.DoubleSide,
        }),
        "Porsche991__headlamp_front",
        1,
      );
    }
  }

  // 4) Split `Object_20` (`exterior_trim_0`) front LED DRL housing into gleaming OEM lower chrome blade
  //    + glossy smoked-chrome upper turn-signal reflector (leaving lower bumper intake slats untouched!)
  if (refs.extTrim0Mesh) {
    const mesh = refs.extTrim0Mesh;
    mesh.updateMatrixWorld(true);
    const geo = mesh.geometry;
    const pos = geo.getAttribute("position");
    const idx = geo.getIndex();
    if (pos) {
      const mw = mesh.matrixWorld;
      const triCount = idx ? idx.count / 3 : pos.count / 3;
      const kept: number[] = [];
      const drlLowerChromeTris: number[] = [];
      const drlUpperOpticTris: number[] = [];

      for (let t = 0; t < triCount; t++) {
        const i0 = idx ? idx.getX(t * 3) : t * 3;
        const i1 = idx ? idx.getX(t * 3 + 1) : t * 3 + 1;
        const i2 = idx ? idx.getX(t * 3 + 2) : t * 3 + 2;
        v0.fromBufferAttribute(pos, i0).applyMatrix4(mw);
        v1.fromBufferAttribute(pos, i1).applyMatrix4(mw);
        v2.fromBufferAttribute(pos, i2).applyMatrix4(mw);
        const yMin = Math.min(v0.y, v1.y, v2.y);
        const yMax = Math.max(v0.y, v1.y, v2.y);
        const cx = (v0.x + v1.x + v2.x) / 3;
        const cy = (v0.y + v1.y + v2.y) / 3;
        const cz = (v0.z + v1.z + v2.z) / 3;
        const ax = Math.abs(cx);

        if (ax >= 0.442 && ax <= 0.802 && yMin >= 0.454 && yMax <= 0.538 && cz >= 1.918 && cz <= 2.174) {
          if (cy <= 0.486) drlLowerChromeTris.push(i0, i1, i2);
          else drlUpperOpticTris.push(i0, i1, i2);
          continue;
        }
        kept.push(i0, i1, i2);
      }

      if (kept.length < triCount * 3) {
        geo.setIndex(kept);
        geo.computeBoundingBox();
        geo.computeBoundingSphere();
      }

      const lowerGeo = extractIndexedSubGeometry(geo, drlLowerChromeTris);
      if (lowerGeo) {
        const m = new THREE.Mesh(
          lowerGeo,
          new THREE.MeshPhysicalMaterial({
            name: "OEM_991_FrontDrl_ChromeBlade",
            color: new THREE.Color("#E8F0F8"),
            metalness: 0.96,
            roughness: 0.06,
            clearcoat: 0.95,
            clearcoatRoughness: 0.02,
            envMapIntensity: 2.3,
            side: THREE.DoubleSide,
          }),
        );
        m.name = "Porsche991__headlamp_front";
        m.userData.preserveGarageMaterial = true;
        mesh.add(m);
      }

      const upperGeo = extractIndexedSubGeometry(geo, drlUpperOpticTris);
      if (upperGeo) {
        const m = new THREE.Mesh(
          upperGeo,
          new THREE.MeshPhysicalMaterial({
            name: "OEM_991_FrontDrl_SmokedChromeOptic",
            color: new THREE.Color("#252B33"),
            metalness: 0.88,
            roughness: 0.11,
            clearcoat: 1.0,
            clearcoatRoughness: 0.02,
            envMapIntensity: 2.0,
            side: THREE.DoubleSide,
          }),
        );
        m.name = "Porsche991__headlamp_front";
        m.userData.preserveGarageMaterial = true;
        mesh.add(m);
      }
    }
  }
}

/**
 * Ultra-fine 1024x256 liquid mirror-chrome micro-prism normal/bump & metallic texture pair
 * for the OEM 991.1 clear LED front-fender side marker (991.631.255.06 / 991.631.256.06).
 * Subtle microscopic ~0.8 mm corner-cube diamond retro-reflector facets catch liquid chrome
 * speculars cleanly without any coarse picket-bar or white-paint look.
 */
function getSideMarkerReflector991Textures(): {
  map: THREE.CanvasTexture;
  bumpMap: THREE.CanvasTexture;
} | null {
  if (cachedSideMarker991Tex) return cachedSideMarker991Tex;
  if (typeof document === "undefined") return null;

  const W = 1024;
  const H = 256;
  const cDiff = document.createElement("canvas");
  cDiff.width = W;
  cDiff.height = H;
  const cBump = document.createElement("canvas");
  cBump.width = W;
  cBump.height = H;
  const gd = cDiff.getContext("2d");
  const gb = cBump.getContext("2d");
  if (!gd || !gb) return null;

  // Deep smooth liquid mirror-chrome parabolic reflection gradient (dark gunmetal edges -> crisp silver core)
  const baseGrad = gd.createLinearGradient(0, 0, 0, H);
  baseGrad.addColorStop(0.0, "#38404B");
  baseGrad.addColorStop(0.14, "#A6B2C0");
  baseGrad.addColorStop(0.36, "#E6EEF7");
  baseGrad.addColorStop(0.52, "#BAC6D4");
  baseGrad.addColorStop(0.70, "#DDE6F0");
  baseGrad.addColorStop(0.88, "#8894A4");
  baseGrad.addColorStop(1.0, "#2E3540");
  gd.fillStyle = baseGrad;
  gd.fillRect(0, 0, W, H);

  gb.fillStyle = "#808080";
  gb.fillRect(0, 0, W, H);

  const splitX = Math.round(W * 0.37);

  // Subtle vertical optical mirror micro-fluting in rear pocket (behind native Object_19 parabolic cup)
  for (let x = 2; x < splitX; x += 6) {
    gd.fillStyle = "rgba(255, 255, 255, 0.14)";
    gd.fillRect(x, 4, 2, H - 8);
    gd.fillStyle = "rgba(28, 34, 44, 0.14)";
    gd.fillRect(x + 3, 4, 2, H - 8);

    gb.fillStyle = "#A4A4A4";
    gb.fillRect(x, 4, 3, H - 8);
    gb.fillStyle = "#5C5C5C";
    gb.fillRect(x + 3, 4, 3, H - 8);
  }

  // Sleek razor-fine metallic crease dividing rear bulb cup from front reflex-reflector bowl
  gd.fillStyle = "rgba(26, 32, 40, 0.65)";
  gd.fillRect(splitX - 2, 0, 4, H);
  gd.fillStyle = "rgba(255, 255, 255, 0.55)";
  gd.fillRect(splitX + 2, 0, 2, H);

  // Ultra-fine microscopic corner-cube diamond cat's-eye retro-reflector facets (6x7 px -> ~0.8 mm scale!)
  const cellW = 7;
  const cellH = 8;
  for (let row = 0; row * cellH < H; row++) {
    const y0 = row * cellH;
    const xOff = (row % 2) * (cellW * 0.5);
    for (let x = splitX + 4 - xOff; x < W; x += cellW) {
      const cx = x + cellW * 0.5;
      const cy = y0 + cellH * 0.5;
      // Subtle metallic micro-facet luminance variation (lets real PBR mirror reflections dominate!)
      gd.fillStyle = "rgba(255, 255, 255, 0.24)";
      gd.beginPath();
      gd.moveTo(cx, y0);
      gd.lineTo(x + cellW, cy);
      gd.lineTo(cx, cy);
      gd.closePath();
      gd.fill();

      gd.fillStyle = "rgba(36, 44, 56, 0.26)";
      gd.beginPath();
      gd.moveTo(x, cy);
      gd.lineTo(cx, y0 + cellH);
      gd.lineTo(cx, cy);
      gd.closePath();
      gd.fill();

      // Delicate optical micro-prism bump pyramid
      gb.fillStyle = "#C8C8C8";
      gb.beginPath();
      gb.moveTo(cx, y0 + 0.5);
      gb.lineTo(x + cellW - 0.5, cy);
      gb.lineTo(cx, y0 + cellH - 0.5);
      gb.lineTo(x + 0.5, cy);
      gb.closePath();
      gb.fill();
      gb.strokeStyle = "#484848";
      gb.lineWidth = 0.8;
      gb.stroke();
    }
  }

  // Delicate dark perimeter shadow vignette (no thick black frame)
  gd.strokeStyle = "rgba(20, 24, 30, 0.72)";
  gd.lineWidth = 6;
  gd.strokeRect(2, 2, W - 4, H - 4);

  cachedSideMarker991Tex = {
    map: makeCanvasTexture(cDiff, true),
    bumpMap: makeCanvasTexture(cBump, false),
  };
  return cachedSideMarker991Tex;
}

/**
 * Upgrade the 991.1 front-fender side marker (`Porsche991__side_repeater` + clear outer lens `Object_3`)
 * into a sleek, jewel-like OEM Porsche 991.631.255.06 / 256.06 liquid mirror-chrome reflector assembly:
 * - Preserves and refines the native sculpted `Object_19` parabolic chrome bulb cup & smooth crystal bulb dome
 * - Recesses the flat matte-black `Object_21` backing plate 13 mm inward inside the cavity
 * - Replaces the front/mid dark void with ONE continuous deeply concave liquid mirror-chrome parabolic
 *   reflex-reflector bowl (subtle stepped optical troughs + ultra-fine 0.8 mm cat's-eye micro-prism bump,
 *   zero coarse slats and zero chalky white washout!) framed by a razor-thin dark graphite perimeter seal.
 */
function buildTwoLayerSideRepeater991(
  repeaterMesh: THREE.Mesh,
  glassMesh: THREE.Mesh,
  trim1Mesh: THREE.Mesh | null,
): void {
  glassMesh.updateMatrixWorld(true);
  repeaterMesh.updateMatrixWorld(true);

  const gGeo = glassMesh.geometry;
  const gPos = gGeo.getAttribute("position");
  if (!gPos) return;
  const gMW = glassMesh.matrixWorld;
  const gIdx = gGeo.getIndex();
  const triCount = gIdx ? gIdx.count / 3 : gPos.count / 3;

  // 1) Collect outer-facing glass vertices strictly belonging to the front fender side markers
  const v0 = new THREE.Vector3();
  const v1 = new THREE.Vector3();
  const v2 = new THREE.Vector3();
  const e1 = new THREE.Vector3();
  const e2 = new THREE.Vector3();
  const nrm = new THREE.Vector3();
  const outerPts: Array<{ ax: number; y: number; z: number }> = [];
  let zMin = Infinity;
  let zMax = -Infinity;

  for (let t = 0; t < triCount; t++) {
    const i0 = gIdx ? gIdx.getX(t * 3) : t * 3;
    const i1 = gIdx ? gIdx.getX(t * 3 + 1) : t * 3 + 1;
    const i2 = gIdx ? gIdx.getX(t * 3 + 2) : t * 3 + 2;
    v0.fromBufferAttribute(gPos, i0).applyMatrix4(gMW);
    v1.fromBufferAttribute(gPos, i1).applyMatrix4(gMW);
    v2.fromBufferAttribute(gPos, i2).applyMatrix4(gMW);
    const cx = (v0.x + v1.x + v2.x) / 3;
    const cy = (v0.y + v1.y + v2.y) / 3;
    const cz = (v0.z + v1.z + v2.z) / 3;
    if (Math.abs(cx) < 0.83 || cy < 0.600 || cy > 0.662 || cz < 1.500 || cz > 1.690) continue;
    e1.subVectors(v1, v0);
    e2.subVectors(v2, v0);
    nrm.crossVectors(e1, e2);
    const nLen = nrm.length();
    if (nLen < 1e-10 || Math.abs(nrm.x) / nLen < 0.45) continue;

    for (const pt of [v0, v1, v2]) {
      outerPts.push({ ax: Math.abs(pt.x), y: pt.y, z: pt.z });
      if (pt.z < zMin) zMin = pt.z;
      if (pt.z > zMax) zMax = pt.z;
    }
  }
  if (outerPts.length < 40 || zMax - zMin < 0.08) return;
  const zSpan = zMax - zMin;

  // 2) Exact convex-envelope vertical bounds [yLo(u), yHi(u)] across 24 Z-bins
  const BINS = 24;
  const yLoBins = new Float32Array(BINS).fill(Infinity);
  const yHiBins = new Float32Array(BINS).fill(-Infinity);
  for (const p of outerPts) {
    const u = Math.max(0, Math.min(1, (p.z - zMin) / zSpan));
    const b = Math.min(BINS - 1, Math.floor(u * BINS));
    if (p.y < yLoBins[b]) yLoBins[b] = p.y;
    if (p.y > yHiBins[b]) yHiBins[b] = p.y;
  }
  for (let pass = 0; pass < 4; pass++) {
    for (let b = 0; b < BINS; b++) {
      if (Number.isFinite(yLoBins[b])) continue;
      const nb = b > 0 && Number.isFinite(yLoBins[b - 1]) ? b - 1 : b + 1;
      if (nb >= 0 && nb < BINS && Number.isFinite(yLoBins[nb])) {
        yLoBins[b] = yLoBins[nb];
        yHiBins[b] = yHiBins[nb];
      }
    }
  }
  const uHull: number[] = [];
  for (let b = 0; b < BINS; b++) {
    while (uHull.length >= 2) {
      const i1 = uHull[uHull.length - 2];
      const i2 = uHull[uHull.length - 1];
      const cross = (i2 - i1) * (yHiBins[b] - yHiBins[i1]) - (yHiBins[i2] - yHiBins[i1]) * (b - i1);
      if (cross >= 0) uHull.pop();
      else break;
    }
    uHull.push(b);
  }
  const yHiEnv = new Float32Array(BINS);
  for (let k = 0; k < uHull.length - 1; k++) {
    const a = uHull[k], c = uHull[k + 1];
    for (let b = a; b <= c; b++) {
      const t = c === a ? 0 : (b - a) / (c - a);
      yHiEnv[b] = yHiBins[a] * (1 - t) + yHiBins[c] * t;
    }
  }
  const lHull: number[] = [];
  for (let b = 0; b < BINS; b++) {
    while (lHull.length >= 2) {
      const i1 = lHull[lHull.length - 2];
      const i2 = lHull[lHull.length - 1];
      const cross = (i2 - i1) * (yLoBins[b] - yLoBins[i1]) - (yLoBins[i2] - yLoBins[i1]) * (b - i1);
      if (cross <= 0) lHull.pop();
      else break;
    }
    lHull.push(b);
  }
  const yLoEnv = new Float32Array(BINS);
  for (let k = 0; k < lHull.length - 1; k++) {
    const a = lHull[k], c = lHull[k + 1];
    for (let b = a; b <= c; b++) {
      const t = c === a ? 0 : (b - a) / (c - a);
      yLoEnv[b] = yLoBins[a] * (1 - t) + yLoBins[c] * t;
    }
  }
  const yLoSm = new Float32Array(yLoEnv);
  const yHiSm = new Float32Array(yHiEnv);
  for (let b = 1; b < BINS - 1; b++) {
    yLoSm[b] = (yLoEnv[b - 1] + 2 * yLoEnv[b] + yLoEnv[b + 1]) * 0.25;
    yHiSm[b] = (yHiEnv[b - 1] + 2 * yHiEnv[b] + yHiEnv[b + 1]) * 0.25;
  }
  const sampleYBounds = (u: number): [number, number] => {
    const f = Math.max(0, Math.min(1, u)) * (BINS - 1);
    const i0 = Math.floor(f);
    const i1 = Math.min(BINS - 1, i0 + 1);
    const t = f - i0;
    return [
      yLoSm[i0] * (1 - t) + yLoSm[i1] * t,
      yHiSm[i0] * (1 - t) + yHiSm[i1] * t,
    ];
  };

  // 3) Build smooth 20x10 outermost surface grid xOuterGrid(u, v) using max(|X|)
  const GU = 20;
  const GV = 10;
  const xGrid = new Float32Array(GU * GV).fill(-Infinity);
  for (const p of outerPts) {
    const u = Math.max(0, Math.min(1, (p.z - zMin) / zSpan));
    const [yLo, yHi] = sampleYBounds(u);
    const v = Math.max(0, Math.min(1, (p.y - yLo) / Math.max(0.008, yHi - yLo)));
    const iu = Math.min(GU - 1, Math.floor(u * GU));
    const iv = Math.min(GV - 1, Math.floor(v * GV));
    const cell = iv * GU + iu;
    if (p.ax > xGrid[cell]) xGrid[cell] = p.ax;
  }
  for (let pass = 0; pass < 6; pass++) {
    for (let iv = 0; iv < GV; iv++) {
      for (let iu = 0; iu < GU; iu++) {
        const c = iv * GU + iu;
        if (Number.isFinite(xGrid[c])) continue;
        let sum = 0;
        let cnt = 0;
        for (const [du, dv] of [[-1, 0], [1, 0], [0, -1], [0, 1]]) {
          const nu = iu + du;
          const nv = iv + dv;
          if (nu >= 0 && nu < GU && nv >= 0 && nv < GV && Number.isFinite(xGrid[nv * GU + nu])) {
            sum += xGrid[nv * GU + nu];
            cnt++;
          }
        }
        if (cnt > 0) xGrid[c] = sum / cnt;
      }
    }
  }
  let smoothX = xGrid;
  for (let pass = 0; pass < 2; pass++) {
    const next = new Float32Array(GU * GV);
    for (let iv = 0; iv < GV; iv++) {
      for (let iu = 0; iu < GU; iu++) {
        let sum = 0;
        let wt = 0;
        for (let dv = -1; dv <= 1; dv++) {
          for (let du = -1; du <= 1; du++) {
            const nu = Math.max(0, Math.min(GU - 1, iu + du));
            const nv = Math.max(0, Math.min(GV - 1, iv + dv));
            const w = (du === 0 ? 2 : 1) * (dv === 0 ? 2 : 1);
            sum += smoothX[nv * GU + nu] * w;
            wt += w;
          }
        }
        next[iv * GU + iu] = sum / wt;
      }
    }
    smoothX = next;
  }
  const sampleSurfaceX = (u: number, v: number): number => {
    const fu = Math.max(0, Math.min(1, u)) * (GU - 1);
    const fv = Math.max(0, Math.min(1, v)) * (GV - 1);
    const u0 = Math.floor(fu);
    const u1 = Math.min(GU - 1, u0 + 1);
    const v0 = Math.floor(fv);
    const v1 = Math.min(GV - 1, v0 + 1);
    const tu = fu - u0;
    const tv = fv - v0;
    const x00 = smoothX[v0 * GU + u0];
    const x10 = smoothX[v0 * GU + u1];
    const x01 = smoothX[v1 * GU + u0];
    const x11 = smoothX[v1 * GU + u1];
    return (x00 * (1 - tu) + x10 * tu) * (1 - tv) + (x01 * (1 - tu) + x11 * tu) * tv;
  };

  // 4) Recess the flat matte-black Object_21 backing plate 13 mm inward inside the side-marker cavity
  if (trim1Mesh) {
    trim1Mesh.updateMatrixWorld(true);
    const tGeo = trim1Mesh.geometry;
    const tPos = tGeo.getAttribute("position");
    if (tPos) {
      const tMW = trim1Mesh.matrixWorld;
      const tInvMW = tMW.clone().invert();
      const vt = new THREE.Vector3();
      let trimModified = false;
      for (let i = 0; i < tPos.count; i++) {
        vt.fromBufferAttribute(tPos, i).applyMatrix4(tMW);
        const ax = Math.abs(vt.x);
        if (ax < 0.835 || vt.z < zMin + 0.002 || vt.z > zMax - 0.001) continue;
        const u = (vt.z - zMin) / zSpan;
        if (u < 0.02 || u > 0.985) continue;
        const [yLo, yHi] = sampleYBounds(u);
        const v = (vt.y - yLo) / Math.max(0.008, yHi - yLo);
        if (v < 0.04 || v > 0.96) continue;
        const depthBehindGlass = sampleSurfaceX(u, v) - ax;
        if (depthBehindGlass > 0.0020 && depthBehindGlass < 0.016) {
          const sgn = vt.x >= 0 ? 1 : -1;
          vt.x -= sgn * 0.013;
          vt.applyMatrix4(tInvMW);
          tPos.setXYZ(i, vt.x, vt.y, vt.z);
          trimModified = true;
        }
      }
      if (trimModified) {
        tPos.needsUpdate = true;
        tGeo.computeVertexNormals();
        tGeo.computeBoundingBox();
        tGeo.computeBoundingSphere();
      }
    }
  }

  // 5) Split stock rear LED pocket (`Object_19`) into its 2 native sculpted Porsche CAD pieces:
  //    - Outer parabolic reflector cup -> pure liquid mirror chrome (zero chalky emissive)
  //    - Inner smooth bullet bulb/LED dome -> sleek SilverVision crystal-chrome bulb jewel
  const repGeo = repeaterMesh.geometry;
  const repPos = repGeo.getAttribute("position");
  const repIdx = repGeo.getIndex();
  const repMW = repeaterMesh.matrixWorld;
  const bulbTris: number[] = [];
  const cupTris: number[] = [];
  if (repPos) {
    const rCount = repIdx ? repIdx.count / 3 : repPos.count / 3;
    for (let t = 0; t < rCount; t++) {
      const i0 = repIdx ? repIdx.getX(t * 3) : t * 3;
      const i1 = repIdx ? repIdx.getX(t * 3 + 1) : t * 3 + 1;
      const i2 = repIdx ? repIdx.getX(t * 3 + 2) : t * 3 + 2;
      v0.fromBufferAttribute(repPos, i0).applyMatrix4(repMW);
      v1.fromBufferAttribute(repPos, i1).applyMatrix4(repMW);
      v2.fromBufferAttribute(repPos, i2).applyMatrix4(repMW);
      const cy = (v0.y + v1.y + v2.y) / 3;
      const cz = (v0.z + v1.z + v2.z) / 3;
      const cx = (v0.x + v1.x + v2.x) / 3;
      // Native inner sculpted bullet dome (island #0: Y 0.625..0.640, Z 1.554..1.578, |X| 0.863..0.8856)
      if (Math.abs(cx) < 0.8857 && cy >= 0.6248 && cy <= 0.6405 && cz >= 1.554 && cz <= 1.5782) {
        bulbTris.push(i0, i1, i2);
      } else {
        cupTris.push(i0, i1, i2);
      }
    }
    if (bulbTris.length > 0 && cupTris.length > 0) {
      repGeo.setIndex(cupTris);
      repGeo.computeBoundingBox();
      repGeo.computeBoundingSphere();
      const bulbGeo = extractIndexedSubGeometry(repGeo, bulbTris);
      if (bulbGeo) {
        const bulbMesh = new THREE.Mesh(
          bulbGeo,
          new THREE.MeshPhysicalMaterial({
            name: "OEM_991_SideMarker_SilverVisionBulb",
            color: new THREE.Color("#E2DFD8"),
            metalness: 0.72,
            roughness: 0.08,
            clearcoat: 1.0,
            clearcoatRoughness: 0.02,
            envMapIntensity: 2.3,
            side: THREE.DoubleSide,
          }),
        );
        bulbMesh.name = "Porsche991__side_repeater";
        bulbMesh.renderOrder = 2;
        bulbMesh.userData.preserveGarageMaterial = true;
        repeaterMesh.add(bulbMesh);
      }
    }
  }

  const prevMats = Array.isArray(repeaterMesh.material)
    ? repeaterMesh.material
    : repeaterMesh.material
      ? [repeaterMesh.material]
      : [];
  for (const m of prevMats) m.dispose();
  repeaterMesh.material = new THREE.MeshPhysicalMaterial({
    name: "OEM_991_SideMarker_RearChromeCup",
    color: new THREE.Color("#E4ECF5"),
    metalness: 0.98,
    roughness: 0.04,
    clearcoat: 0.95,
    clearcoatRoughness: 0.02,
    envMapIntensity: 2.5,
    side: THREE.DoubleSide,
  });
  repeaterMesh.renderOrder = 1;
  repeaterMesh.userData.preserveGarageMaterial = true;

  // Map (side, u, v, depthMeters inward from Object_3 outer lens) -> repeaterMesh local space
  const invMW = repeaterMesh.matrixWorld.clone().invert();
  const toLocal = (side: -1 | 1, u: number, v: number, depth: number): THREE.Vector3 => {
    const z = zMin + u * zSpan;
    const [yLo, yHi] = sampleYBounds(u);
    const y = yLo + v * (yHi - yLo);
    const x = side * (sampleSurfaceX(u, v) - depth);
    return new THREE.Vector3(x, y, z).applyMatrix4(invMW);
  };

  type GeoBuilder = {
    addQuad: (
      p0: THREE.Vector3,
      p1: THREE.Vector3,
      p2: THREE.Vector3,
      p3: THREE.Vector3,
      uv0?: [number, number],
      uv1?: [number, number],
      uv2?: [number, number],
      uv3?: [number, number],
    ) => void;
    build: () => THREE.BufferGeometry;
  };
  const makeBuilder = (): GeoBuilder => {
    const posArr: number[] = [];
    const uvArr: number[] = [];
    const idxArr: number[] = [];
    return {
      addQuad(p0, p1, p2, p3, uv0 = [0, 0], uv1 = [1, 0], uv2 = [1, 1], uv3 = [0, 1]) {
        const base = posArr.length / 3;
        posArr.push(
          p0.x, p0.y, p0.z,
          p1.x, p1.y, p1.z,
          p2.x, p2.y, p2.z,
          p3.x, p3.y, p3.z,
        );
        uvArr.push(uv0[0], uv0[1], uv1[0], uv1[1], uv2[0], uv2[1], uv3[0], uv3[1]);
        idxArr.push(base, base + 1, base + 2, base, base + 2, base + 3);
      },
      build() {
        const g = new THREE.BufferGeometry();
        g.setAttribute("position", new THREE.Float32BufferAttribute(posArr, 3));
        g.setAttribute("uv", new THREE.Float32BufferAttribute(uvArr, 2));
        g.setIndex(idxArr);
        g.computeVertexNormals();
        return g;
      },
    };
  };

  const housingB = makeBuilder();   // Razor-thin dark-graphite perimeter housing seal
  const reflectorB = makeBuilder(); // Continuous deeply-sculpted liquid mirror-chrome parabolic reflector bowl

  for (const side of [-1, 1] as const) {
    // A) Sleek razor-thin recessed dark perimeter seal walls (u = 0.015..0.988)
    const wallU = 28;
    for (let i = 0; i < wallU; i++) {
      const ua = 0.015 + (0.973 * i) / wallU;
      const ub = 0.015 + (0.973 * (i + 1)) / wallU;
      housingB.addQuad(
        toLocal(side, ua, 0.985, 0.0024),
        toLocal(side, ub, 0.985, 0.0024),
        toLocal(side, ub, 0.955, 0.0125),
        toLocal(side, ua, 0.955, 0.0125),
      );
      housingB.addQuad(
        toLocal(side, ua, 0.045, 0.0125),
        toLocal(side, ub, 0.045, 0.0125),
        toLocal(side, ub, 0.015, 0.0024),
        toLocal(side, ua, 0.015, 0.0024),
      );
    }

    // B) ONE continuous, silky-smooth, high-resolution (64x20) sculpted liquid mirror-chrome parabolic bowl:
    //    - Rear LED chamber (u < 0.37): deep mirror chrome backing behind Object_19 parabolic cup
    //    - Front/Mid reflex chamber (u = 0.37..0.988): deep concave parabolic mirror trough with 2 delicate
    //      molded optical step contours & subtle 0.16 mm micro-ripple catching pure metallic reflections!
    const nu = 64;
    const nv = 20;
    const bowlDepth = (u: number, v: number): number => {
      const tipScale = u > 0.84 ? Math.max(0.35, 1 - ((u - 0.84) / 0.15) * 0.65) : 1.0;
      const vn = v * 2 - 1; // -1..+1
      const vDish = 1 - vn * vn;
      if (u < 0.36) {
        return 0.0124 + 0.0024 * vDish;
      }
      const blend = Math.min(1, (u - 0.36) / 0.03);
      // Two delicate smooth parabolic mirror troughs molded continuously along the horizontal axis
      const dualTrough = 0.0052 + 0.0046 * vDish * tipScale - 0.00075 * Math.cos(3 * Math.PI * vn) * vDish * tipScale;
      // Subtle ultra-fine optical micro-wave (0.15 mm — catches soft specular shimmer, never looks like bars!)
      const microOptic = 0.00015 * Math.cos(84 * Math.PI * u) * vDish * tipScale;
      return (0.0124 + 0.0024 * vDish) * (1 - blend) + (dualTrough + microOptic) * blend;
    };

    for (let iu = 0; iu < nu; iu++) {
      const ua = 0.016 + (0.972 * iu) / nu;
      const ub = 0.016 + (0.972 * (iu + 1)) / nu;
      for (let iv = 0; iv < nv; iv++) {
        const va = 0.038 + (0.924 * iv) / nv;
        const vb = 0.038 + (0.924 * (iv + 1)) / nv;
        reflectorB.addQuad(
          toLocal(side, ua, va, bowlDepth(ua, va)),
          toLocal(side, ub, va, bowlDepth(ub, va)),
          toLocal(side, ub, vb, bowlDepth(ub, vb)),
          toLocal(side, ua, vb, bowlDepth(ua, vb)),
          [ua, va],
          [ub, va],
          [ub, vb],
          [ua, vb],
        );
      }
    }
  }

  const reflTex = getSideMarkerReflector991Textures();
  const addChildPart = (
    geometry: THREE.BufferGeometry,
    material: THREE.Material,
    renderOrder: number,
  ) => {
    const child = new THREE.Mesh(geometry, material);
    child.name = "Porsche991__side_repeater";
    child.renderOrder = renderOrder;
    child.userData.preserveGarageMaterial = true;
    repeaterMesh.add(child);
  };

  addChildPart(
    housingB.build(),
    new THREE.MeshStandardMaterial({
      name: "OEM_991_SideMarker_DarkHousing",
      color: new THREE.Color("#16191E"),
      metalness: 0.14,
      roughness: 0.50,
      side: THREE.DoubleSide,
    }),
    1,
  );

  addChildPart(
    reflectorB.build(),
    new THREE.MeshPhysicalMaterial({
      name: "OEM_991_SideMarker_LiquidChromeReflector",
      color: new THREE.Color("#DCE4EE"),
      map: reflTex?.map ?? null,
      bumpMap: reflTex?.bumpMap ?? null,
      bumpScale: 0.0018,
      metalness: 0.96,
      roughness: 0.065,
      clearcoat: 0.95,
      clearcoatRoughness: 0.02,
      envMapIntensity: 2.45,
      side: THREE.DoubleSide,
    }),
    1,
  );
}

function projectRearReflector991UVs(mesh: THREE.Mesh) {
  const geo = mesh.geometry.clone();
  const pos = geo.getAttribute("position");
  if (!pos) return;
  const mw = mesh.matrixWorld;
  const n = pos.count;
  const vTmp = new THREE.Vector3();
  const axArr = new Float32Array(n);
  const yArr = new Float32Array(n);
  let xMin = Infinity, xMax = -Infinity, yMin = Infinity, yMax = -Infinity;
  for (let i = 0; i < n; i++) {
    vTmp.fromBufferAttribute(pos, i).applyMatrix4(mw);
    const ax = Math.abs(vTmp.x);
    axArr[i] = ax;
    yArr[i] = vTmp.y;
    if (ax < xMin) xMin = ax;
    if (ax > xMax) xMax = ax;
    if (vTmp.y < yMin) yMin = vTmp.y;
    if (vTmp.y > yMax) yMax = vTmp.y;
  }
  const uvOut = new Float32Array(n * 2);
  const dx = Math.max(1e-4, xMax - xMin);
  const dy = Math.max(1e-4, yMax - yMin);
  for (let i = 0; i < n; i++) {
    uvOut[i * 2] = (axArr[i] - xMin) / dx;
    uvOut[i * 2 + 1] = (yArr[i] - yMin) / dy;
  }
  geo.setAttribute("uv", new THREE.BufferAttribute(uvOut, 2));
  mesh.geometry.dispose();
  mesh.geometry = geo;
}

/**
 * Outer polycarbonate shell RGBA texture for the 2-layer 991.1 tail lamp:
 * - Translucent deep ruby-red polycarbonate (alpha ~0.48..0.64) so the real 3D chrome
 *   reflector bowl, chrome stepped fins, 10 brake-LED cups & LED tubes shine through with depth!
 * - Crystal-clear un-tinted horizontal window (alpha ~0.12) over the 3D chrome reverse/turn bar
 * - Thin dark smoked-black outer rubber gasket hugging the perimeter
 */
function getTailLampOuterLensTextures(): TailLampOuterTexSet | null {
  if (cachedTailOuterTex) return cachedTailOuterTex;
  if (typeof document === "undefined") return null;

  const W = 1024;
  const H = 512;
  const cDiff = document.createElement("canvas");
  cDiff.width = W;
  cDiff.height = H;
  const cBump = document.createElement("canvas");
  cBump.width = W;
  cBump.height = H;
  const gd = cDiff.getContext("2d");
  const gb = cBump.getContext("2d");
  if (!gd || !gb) return null;

  const rrect = (
    ctx: CanvasRenderingContext2D,
    x: number,
    y: number,
    w: number,
    h: number,
    r: number,
  ) => {
    const rr = Math.min(r, w * 0.5, h * 0.5);
    ctx.beginPath();
    ctx.moveTo(x + rr, y);
    ctx.lineTo(x + w - rr, y);
    ctx.quadraticCurveTo(x + w, y, x + w, y + rr);
    ctx.lineTo(x + w, y + h - rr);
    ctx.quadraticCurveTo(x + w, y + h, x + w - rr, y + h);
    ctx.lineTo(x + rr, y + h);
    ctx.quadraticCurveTo(x, y + h, x, y + h - rr);
    ctx.lineTo(x, y + rr);
    ctx.quadraticCurveTo(x, y, x + rr, y);
    ctx.closePath();
  };

  // Clear transparent canvas
  gd.clearRect(0, 0, W, H);
  gb.fillStyle = "#808080";
  gb.fillRect(0, 0, W, H);

  // 1. Translucent jewel-ruby polycarbonate base (alpha 0.52 in main zone, richer 0.68 toward outer tip)
  const rubyG = gd.createLinearGradient(0, 0, W, 0);
  rubyG.addColorStop(0.0, "rgba(182, 8, 18, 0.56)");
  rubyG.addColorStop(0.55, "rgba(196, 8, 18, 0.50)");
  rubyG.addColorStop(0.84, "rgba(176, 6, 16, 0.62)");
  rubyG.addColorStop(1.0, "rgba(120, 4, 12, 0.74)");
  gd.fillStyle = rubyG;
  gd.fillRect(0, 0, W, H);

  // Slightly deeper ruby tint along top & bottom optical edges for liquid-glass thickness feel
  const vEdgeG = gd.createLinearGradient(0, 0, 0, H);
  vEdgeG.addColorStop(0.0, "rgba(110, 4, 10, 0.42)");
  vEdgeG.addColorStop(0.14, "rgba(160, 6, 14, 0.06)");
  vEdgeG.addColorStop(0.50, "rgba(0, 0, 0, 0.0)");
  vEdgeG.addColorStop(0.86, "rgba(160, 6, 14, 0.06)");
  vEdgeG.addColorStop(1.0, "rgba(110, 4, 10, 0.42)");
  gd.fillStyle = vEdgeG;
  gd.fillRect(0, 0, W, H);

  // Subtle horizontal optical refraction ribs molded inside the outer red polycarbonate shell
  for (let y = 26; y <= 76; y += 9) {
    gb.fillStyle = "#9A9A9A";
    gb.fillRect(42, y, 890, 3);
    gb.fillStyle = "#686868";
    gb.fillRect(42, y + 4, 890, 3);
  }
  for (let y = 434; y <= 484; y += 9) {
    gb.fillStyle = "#9A9A9A";
    gb.fillRect(42, y, 890, 3);
    gb.fillStyle = "#686868";
    gb.fillRect(42, y + 4, 890, 3);
  }

  // 2. CRYSTAL-CLEAR UN-TINTED HORIZONTAL REVERSE & TURN WINDOW (cuts out red tint cleanly!)
  // Matches the 3D chrome reverse trough at u ∈ [0.088..0.768], v ∈ [0.460..0.602]
  // Canvas y = (1 - v) * H => v=0.602 -> y=204, v=0.460 -> y=276
  const winX = 88;
  const winW = 700;
  const winY = 204;
  const winH = 72;

  gd.save();
  gd.globalCompositeOperation = "destination-out";
  rrect(gd, winX, winY, winW, winH, 10);
  gd.fillStyle = "rgba(0, 0, 0, 1.0)";
  gd.fill();
  gd.restore();

  // Fill cut-out window with ultra-clear glass sheen (alpha 0.13) so 3D chrome reverse bar gleams white-silver
  rrect(gd, winX, winY, winW, winH, 10);
  gd.fillStyle = "rgba(242, 248, 255, 0.13)";
  gd.fill();

  // Crisp subtle edge refraction outline around the clear window
  rrect(gd, winX, winY, winW, winH, 10);
  gd.strokeStyle = "rgba(95, 6, 12, 0.58)";
  gd.lineWidth = 4;
  gd.stroke();

  // 3. Thin dark smoked-black outer rubber perimeter gasket
  gd.strokeStyle = "rgba(18, 2, 4, 0.94)";
  gd.lineWidth = 18;
  gd.strokeRect(4, 4, W - 8, H - 8);

  cachedTailOuterTex = {
    map: makeCanvasTexture(cDiff, true),
    bumpMap: makeCanvasTexture(cBump, false),
  };
  return cachedTailOuterTex;
}

/**
 * High-contrast metallic chrome reflector textures for the recessed 3D internal housing
 * and the fluted silver-chrome reverse/turn trough behind the clear outer polycarbonate window.
 */
function getTailLampInnerChromeTextures(): TailLampInnerTexSet | null {
  if (cachedTailInnerTex) return cachedTailInnerTex;
  if (typeof document === "undefined") return null;

  // 1) Backing chrome parabolic reflector dish (512x256)
  const W = 512;
  const H = 256;
  const cBack = document.createElement("canvas");
  cBack.width = W;
  cBack.height = H;
  const cBackB = document.createElement("canvas");
  cBackB.width = W;
  cBackB.height = H;
  const gb = cBack.getContext("2d");
  const gbb = cBackB.getContext("2d");
  if (!gb || !gbb) return null;

  // Metallic silver-chrome base with darker metallic recessed horizontal optical bands
  const bg = gb.createLinearGradient(0, 0, 0, H);
  bg.addColorStop(0.0, "#8A94A0");
  bg.addColorStop(0.14, "#F0F5FB");
  bg.addColorStop(0.24, "#68727E"); // darker chrome recess behind brake cups
  bg.addColorStop(0.42, "#BCC6D2");
  bg.addColorStop(0.58, "#8A94A2");
  bg.addColorStop(0.76, "#DFE7F0"); // bright chrome cat's-eye chamber
  bg.addColorStop(0.90, "#F4F8FD");
  bg.addColorStop(1.0, "#7C8692");
  gb.fillStyle = bg;
  gb.fillRect(0, 0, W, H);

  gbb.fillStyle = "#808080";
  gbb.fillRect(0, 0, W, H);

  // Horizontal & vertical chrome micro-faceted parabolic optics across lower & outer zones
  for (let y = 148; y < 214; y += 7) {
    gb.fillStyle = "rgba(255, 255, 255, 0.42)";
    gb.fillRect(44, y, 424, 3);
    gb.fillStyle = "rgba(32, 38, 46, 0.34)";
    gb.fillRect(44, y + 3, 424, 2);
    gbb.fillStyle = "#E0E0E0";
    gbb.fillRect(44, y, 424, 3);
    gbb.fillStyle = "#404040";
    gbb.fillRect(44, y + 3, 424, 3);
  }
  for (let x = 44; x < 476; x += 9) {
    gb.fillStyle = "rgba(255, 255, 255, 0.22)";
    gb.fillRect(x, 148, 3, 66);
    gbb.fillStyle = "#C8C8C8";
    gbb.fillRect(x, 148, 3, 66);
  }

  // 2) Fluted mirror-silver reverse/turn bar (512x128)
  const RW = 512;
  const RH = 128;
  const cRev = document.createElement("canvas");
  cRev.width = RW;
  cRev.height = RH;
  const cRevB = document.createElement("canvas");
  cRevB.width = RW;
  cRevB.height = RH;
  const gr = cRev.getContext("2d");
  const grb = cRevB.getContext("2d");
  if (!gr || !grb) return null;

  const rg = gr.createLinearGradient(0, 0, 0, RH);
  rg.addColorStop(0.0, "#9EA8B4");
  rg.addColorStop(0.22, "#F4F8FD");
  rg.addColorStop(0.47, "#D6E0EC");
  rg.addColorStop(0.52, "#7C8694"); // crisp center chrome groove seam
  rg.addColorStop(0.76, "#F6FAFF");
  rg.addColorStop(1.0, "#A4AEB9");
  gr.fillStyle = rg;
  gr.fillRect(0, 0, RW, RH);

  grb.fillStyle = "#808080";
  grb.fillRect(0, 0, RW, RH);

  // Vertical crystal-chrome optical prism flutes
  for (let x = 0; x < RW; x += 8) {
    gr.fillStyle = "rgba(56, 66, 78, 0.30)";
    gr.fillRect(x, 4, 3, RH - 8);
    gr.fillStyle = "rgba(255, 255, 255, 0.62)";
    gr.fillRect(x + 3, 4, 3, RH - 8);
    grb.fillStyle = "#484848";
    grb.fillRect(x, 4, 4, RH - 8);
    grb.fillStyle = "#F0F0F0";
    grb.fillRect(x + 4, 4, 4, RH - 8);
  }
  // Center chrome ridge highlight
  gr.fillStyle = "rgba(255, 255, 255, 0.78)";
  gr.fillRect(0, RH * 0.5 - 4, RW, 3);

  cachedTailInnerTex = {
    chromeBackingMap: makeCanvasTexture(cBack, true),
    chromeBackingBump: makeCanvasTexture(cBackB, false),
    reverseFluteMap: makeCanvasTexture(cRev, true),
    reverseFluteBump: makeCanvasTexture(cRevB, false),
  };
  return cachedTailInnerTex;
}

function getRearReflector991Textures(): {
  map: THREE.CanvasTexture;
  bumpMap: THREE.CanvasTexture;
} | null {
  if (cachedReflector991Tex) return cachedReflector991Tex;
  if (typeof document === "undefined") return null;

  const W = 256;
  const H = 64;
  const cDiff = document.createElement("canvas");
  cDiff.width = W;
  cDiff.height = H;
  const cBump = document.createElement("canvas");
  cBump.width = W;
  cBump.height = H;
  const gd = cDiff.getContext("2d");
  const gb = cBump.getContext("2d");
  if (!gd || !gb) return null;

  const g = gd.createLinearGradient(0, 0, 0, H);
  g.addColorStop(0.0, "#6E050A");
  g.addColorStop(0.5, "#C8101A");
  g.addColorStop(1.0, "#7C060C");
  gd.fillStyle = g;
  gd.fillRect(0, 0, W, H);

  gb.fillStyle = "#808080";
  gb.fillRect(0, 0, W, H);

  // Vertical cat's-eye micro-prism flutes
  for (let x = 6; x < W - 6; x += 6) {
    gd.fillStyle = "rgba(255, 110, 120, 0.28)";
    gd.fillRect(x, 6, 2, H - 12);
    gd.fillStyle = "rgba(40, 0, 4, 0.32)";
    gd.fillRect(x + 3, 6, 2, H - 12);
    gb.fillStyle = "#E0E0E0";
    gb.fillRect(x, 6, 3, H - 12);
    gb.fillStyle = "#484848";
    gb.fillRect(x + 3, 6, 3, H - 12);
  }
  // Thin dark perimeter gasket (2px so prism body stays bright crimson on small reflector)
  gd.strokeStyle = "#2A0306";
  gd.lineWidth = 4;
  gd.strokeRect(1, 1, W - 2, H - 2);

  cachedReflector991Tex = {
    map: makeCanvasTexture(cDiff, true),
    bumpMap: makeCanvasTexture(cBump, false),
  };
  return cachedReflector991Tex;
}

// =============================================================================
// OEM 991.1 FRONT HOOD PORSCHE CREST (991.559.211.00 + GASKET 991.559.212.00)
// =============================================================================
type HoodCrest991TexSet = {
  map: THREE.CanvasTexture;
  bumpMap: THREE.CanvasTexture;
  ready: boolean;
  listeners: Set<() => void>;
};

let cachedHoodCrest991Tex: HoodCrest991TexSet | null = null;

function getHoodCrest991Textures(onReady?: () => void): HoodCrest991TexSet | null {
  if (typeof document === "undefined") return null;
  if (cachedHoodCrest991Tex) {
    if (onReady && !cachedHoodCrest991Tex.ready) {
      cachedHoodCrest991Tex.listeners.add(onReady);
    }
    return cachedHoodCrest991Tex;
  }

  const W = 512;
  const H = 640;
  const cDiff = document.createElement("canvas");
  cDiff.width = W;
  cDiff.height = H;
  const cBump = document.createElement("canvas");
  cBump.width = W;
  cBump.height = H;
  const gd = cDiff.getContext("2d");
  const gb = cBump.getContext("2d");
  if (!gd || !gb) return null;

  gd.fillStyle = "#CFA854";
  gd.fillRect(0, 0, W, H);
  gb.fillStyle = "#808080";
  gb.fillRect(0, 0, W, H);

  const map = makeCanvasTexture(cDiff, true);
  map.wrapS = map.wrapT = THREE.ClampToEdgeWrapping;
  const bumpMap = makeCanvasTexture(cBump, false);
  bumpMap.wrapS = bumpMap.wrapT = THREE.ClampToEdgeWrapping;

  const entry: HoodCrest991TexSet = {
    map,
    bumpMap,
    ready: false,
    listeners: new Set(onReady ? [onReady] : []),
  };
  cachedHoodCrest991Tex = entry;

  const img = new Image();
  img.onload = () => {
    gd.fillStyle = "#D4AE5E";
    gd.fillRect(0, 0, W, H);
    gd.drawImage(img, 0, 0, W, H);
    map.needsUpdate = true;

    try {
      const id = gd.getImageData(0, 0, W, H);
      const bd = gb.createImageData(W, H);
      const src = id.data;
      const dst = bd.data;
      for (let i = 0; i < src.length; i += 4) {
        const r = src[i]!;
        const g = src[i + 1]!;
        const b = src[i + 2]!;
        const lum = Math.min(255, Math.max(0, Math.round(r * 0.45 + g * 0.45 + b * 0.10)));
        const h = Math.min(255, Math.max(24, Math.round(52 + lum * 0.78)));
        dst[i] = dst[i + 1] = dst[i + 2] = h;
        dst[i + 3] = 255;
      }
      gb.putImageData(bd, 0, 0);
      bumpMap.needsUpdate = true;
    } catch {
      // ignore if canvas readback unavailable
    }

    entry.ready = true;
    for (const cb of entry.listeners) cb();
    entry.listeners.clear();
  };
  img.src = crestUrl;

  return entry;
}

/**
 * Replace the blank silver hood cutout island inside `Porsche991__detail_R5Mtl` with a physical
 * 2-layer 3D OEM Porsche Hood Crest using the EXACT hood-cutout geometry of `carrera-s-991-1.glb`
 * (0.00 mm gap against `11Mtl`):
 *   - Layer 1 (`Porsche991__hood_crest_gasket`): exact cutout triangles in matte-black EPDM rubber
 *     (991.559.212.00), expanded 1% into the paint recess so zero background ever bleeds through.
 *   - Layer 2 (`Porsche991__hood_crest`): exact same shield silhouette inset to 93% with a 1.6 mm
 *     chamfered champagne-gold perimeter rim + clearcoat cloisonné enamel face mapped 1:1 with the
 *     official `porsche-crest.webp` (991.559.211.00).
 */
function buildHoodCrest991(
  r5Mesh: THREE.Mesh,
  bodyScene: THREE.Object3D,
  onReady?: () => void,
): void {
  const geom = r5Mesh.geometry;
  const posAttr = geom.getAttribute("position");
  if (!posAttr) return;

  bodyScene.updateMatrixWorld(true);
  r5Mesh.updateMatrixWorld(true);

  const idxAttr = geom.getIndex();
  const triCount = idxAttr ? Math.floor(idxAttr.count / 3) : Math.floor(posAttr.count / 3);
  const keptIndices: number[] = [];
  const crestTris: Array<[THREE.Vector3, THREE.Vector3, THREE.Vector3]> = [];
  const a = new THREE.Vector3();
  const b = new THREE.Vector3();
  const c = new THREE.Vector3();

  for (let t = 0; t < triCount; t++) {
    const i0 = idxAttr ? idxAttr.getX(t * 3) : t * 3;
    const i1 = idxAttr ? idxAttr.getX(t * 3 + 1) : t * 3 + 1;
    const i2 = idxAttr ? idxAttr.getX(t * 3 + 2) : t * 3 + 2;
    a.fromBufferAttribute(posAttr, i0).applyMatrix4(r5Mesh.matrixWorld);
    b.fromBufferAttribute(posAttr, i1).applyMatrix4(r5Mesh.matrixWorld);
    c.fromBufferAttribute(posAttr, i2).applyMatrix4(r5Mesh.matrixWorld);
    const cx = (a.x + b.x + c.x) / 3;
    const cz = (a.z + b.z + c.z) / 3;
    if (Math.abs(cx) < 0.065 && cz > 1.92) {
      crestTris.push([a.clone(), b.clone(), c.clone()]);
    } else {
      keptIndices.push(i0, i1, i2);
    }
  }

  if (crestTris.length < 4) return;

  // Strip ONLY the nose crest cutout triangles from R5Mtl (keeping headlamp chrome rings intact)
  if (keptIndices.length > 0) {
    geom.setIndex(keptIndices);
    geom.clearGroups();
    geom.addGroup(0, keptIndices.length, 0);
    geom.computeBoundingBox();
    geom.computeBoundingSphere();
  }

  // Measure exact bounds, centroid, and outward hood normal directly from the extracted triangles
  let minX = Infinity, maxX = -Infinity;
  let minZ = Infinity, maxZ = -Infinity;
  const centerWorld = new THREE.Vector3();
  const avgNormal = new THREE.Vector3();
  const e1 = new THREE.Vector3();
  const e2 = new THREE.Vector3();
  const tn = new THREE.Vector3();
  let vCount = 0;

  for (const [p0, p1, p2] of crestTris) {
    for (const p of [p0, p1, p2]) {
      if (p.x < minX) minX = p.x;
      if (p.x > maxX) maxX = p.x;
      if (p.z < minZ) minZ = p.z;
      if (p.z > maxZ) maxZ = p.z;
      centerWorld.add(p);
      vCount++;
    }
    e1.subVectors(p1, p0);
    e2.subVectors(p2, p0);
    tn.crossVectors(e1, e2);
    if (tn.y < 0) tn.negate();
    avgNormal.add(tn);
  }
  centerWorld.divideScalar(vCount);
  if (avgNormal.lengthSq() < 1e-10) avgNormal.set(0, 0.905, 0.425);
  avgNormal.normalize();

  const spanX = Math.max(1e-4, maxX - minX);
  const spanZ = Math.max(1e-4, maxZ - minZ);
  const worldToBodyLocal = bodyScene.matrixWorld.clone().invert();

  // Deduplicate exact boundary vertices and sort angularly around centroid to build the clean perimeter wall
  const uniqueVerts: THREE.Vector3[] = [];
  for (const tri of crestTris) {
    for (const p of tri) {
      if (!uniqueVerts.some((q) => q.distanceToSquared(p) < 1e-10)) {
        uniqueVerts.push(p.clone());
      }
    }
  }
  // Keep boundary vertices (all 22 cutout vertices lie on the perimeter of the shield!)
  const uAxis = new THREE.Vector3(1, 0, 0);
  const vAxis = new THREE.Vector3().crossVectors(avgNormal, uAxis).normalize();
  if (vAxis.z > 0) vAxis.negate(); // +v points rear/up toward windshield

  // Helper: scale point radially around centerWorld in the hood tangent plane and lift along avgNormal
  const transformPt = (p: THREE.Vector3, radialScale: number, lift: number): THREE.Vector3 => {
    const d = p.clone().sub(centerWorld);
    const dn = d.dot(avgNormal);
    const dt = d.addScaledVector(avgNormal, -dn);
    return centerWorld
      .clone()
      .addScaledVector(dt, radialScale)
      .addScaledVector(avgNormal, dn + lift);
  };

  // Build outward-oriented triangulated mesh from the EXACT cutout triangles
  const buildFromCutoutTris = (
    radialScale: number,
    lift: number,
    domeLift: number,
    withUv: boolean,
  ): THREE.BufferGeometry => {
    const positions: number[] = [];
    const uvs: number[] = [];
    const halfX = spanX * 0.5 * radialScale;
    const halfZ = spanZ * 0.5 * radialScale;

    const pushVert = (pRaw: THREE.Vector3) => {
      const p = transformPt(pRaw, radialScale, lift);
      if (domeLift > 0) {
        const nx = (p.x - centerWorld.x) / Math.max(1e-4, halfX);
        const nz = (p.z - centerWorld.z) / Math.max(1e-4, halfZ);
        const d = Math.max(0, 1 - 0.65 * nx * nx - 0.65 * nz * nz);
        p.addScaledVector(avgNormal, domeLift * d);
      }
      if (withUv) {
        const u = THREE.MathUtils.clamp((pRaw.x - minX) / spanX, 0, 1);
        const v = THREE.MathUtils.clamp((maxZ - pRaw.z) / spanZ, 0, 1);
        uvs.push(u, v);
      }
      p.applyMatrix4(worldToBodyLocal);
      positions.push(p.x, p.y, p.z);
    };

    for (const [p0, p1, p2] of crestTris) {
      e1.subVectors(p1, p0);
      e2.subVectors(p2, p0);
      tn.crossVectors(e1, e2);
      // Enforce strictly outward (+avgNormal) CCW winding so zero backface culling ever occurs
      if (tn.dot(avgNormal) >= 0) {
        pushVert(p0);
        pushVert(p1);
        pushVert(p2);
      } else {
        pushVert(p0);
        pushVert(p2);
        pushVert(p1);
      }
    }

    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.Float32BufferAttribute(positions, 3));
    if (withUv) {
      g.setAttribute("uv", new THREE.Float32BufferAttribute(uvs, 2));
    }
    g.computeVertexNormals();
    return g;
  };

  // Build crisp chamfered 3D side skirt connecting two scaled/lifted loops of the exact shield boundary
  const buildPerimeterSkirt = (
    scaleBot: number,
    liftBot: number,
    scaleTop: number,
    liftTop: number,
  ): THREE.BufferGeometry => {
    // Extract true boundary edges (edges used by only 1 triangle in crestTris)
    const quant = (p: THREE.Vector3) =>
      `${Math.round(p.x * 1e5)}_${Math.round(p.y * 1e5)}_${Math.round(p.z * 1e5)}`;
    const edgeCount = new Map<string, { p0: THREE.Vector3; p1: THREE.Vector3; count: number }>();
    for (const [p0, p1, p2] of crestTris) {
      // Orient triangle outward first
      e1.subVectors(p1, p0);
      e2.subVectors(p2, p0);
      const verts = e1.cross(e2).dot(avgNormal) >= 0 ? [p0, p1, p2] : [p0, p2, p1];
      for (let k = 0; k < 3; k++) {
        const va = verts[k]!;
        const vb = verts[(k + 1) % 3]!;
        const ka = quant(va);
        const kb = quant(vb);
        const key = ka < kb ? `${ka}|${kb}` : `${kb}|${ka}`;
        const prev = edgeCount.get(key);
        if (prev) {
          prev.count++;
        } else {
          edgeCount.set(key, { p0: va, p1: vb, count: 1 });
        }
      }
    }
    const positions: number[] = [];
    for (const edge of edgeCount.values()) {
      if (edge.count !== 1) continue;
      const b0 = transformPt(edge.p0, scaleBot, liftBot).applyMatrix4(worldToBodyLocal);
      const b1 = transformPt(edge.p1, scaleBot, liftBot).applyMatrix4(worldToBodyLocal);
      const t1 = transformPt(edge.p1, scaleTop, liftTop).applyMatrix4(worldToBodyLocal);
      const t0 = transformPt(edge.p0, scaleTop, liftTop).applyMatrix4(worldToBodyLocal);
      positions.push(
        b0.x, b0.y, b0.z, b1.x, b1.y, b1.z, t1.x, t1.y, t1.z,
        b0.x, b0.y, b0.z, t1.x, t1.y, t1.z, t0.x, t0.y, t0.z,
      );
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.Float32BufferAttribute(positions, 3));
    g.computeVertexNormals();
    return g;
  };

  // Layer 1: Exact-fit matte-black EPDM rubber gasket (991.559.212.00) sealing 100% of the hood cutout
  const gasketGeo = buildFromCutoutTris(1.03, 0.0005, 0, false);
  const gasketMat = new THREE.MeshStandardMaterial({
    name: "OEM_991_HoodCrest_Gasket",
    color: new THREE.Color("#161719"),
    metalness: 0.0,
    roughness: 0.84,
    side: THREE.DoubleSide,
  });
  const gasketMesh = new THREE.Mesh(gasketGeo, gasketMat);
  gasketMesh.name = "Porsche991__hood_crest_gasket";
  gasketMesh.userData.preserveGarageMaterial = true;
  bodyScene.add(gasketMesh);

  // Layer 2A: Sculpted 1.6 mm champagne-gold beveled perimeter wall (991.559.211.00)
  const rimGeo = buildPerimeterSkirt(0.955, 0.0004, 0.925, 0.0020);
  const goldMat = new THREE.MeshPhysicalMaterial({
    name: "OEM_991_HoodCrest_GoldRim",
    color: new THREE.Color("#D4AE5E"),
    metalness: 0.88,
    roughness: 0.20,
    clearcoat: 0.85,
    clearcoatRoughness: 0.06,
    side: THREE.DoubleSide,
  });
  const rimMesh = new THREE.Mesh(rimGeo, goldMat);
  rimMesh.name = "Porsche991__hood_crest";
  rimMesh.userData.preserveGarageMaterial = true;
  bodyScene.add(rimMesh);

  // Layer 2B: Clearcoat cloisonné enamel Porsche crest face sitting cleanly at +2.0 mm inside the gold bevel
  const faceGeo = buildFromCutoutTris(0.925, 0.00205, 0.00045, true);
  const tex = getHoodCrest991Textures(onReady);
  const faceMat = new THREE.MeshPhysicalMaterial({
    name: "OEM_991_HoodCrest_EnamelFace",
    color: new THREE.Color("#FFFFFF"),
    map: tex?.map ?? null,
    bumpMap: tex?.bumpMap ?? null,
    bumpScale: 0.0010,
    metalness: 0.30,
    roughness: 0.18,
    clearcoat: 1.0,
    clearcoatRoughness: 0.04,
  });
  const faceMesh = new THREE.Mesh(faceGeo, faceMat);
  faceMesh.name = "Porsche991__hood_crest_face";
  faceMesh.userData.preserveGarageMaterial = true;
  bodyScene.add(faceMesh);
}

let cachedCaliperLogoTex: THREE.CanvasTexture | null = null;
function getCaliperPorscheLogoTex(): THREE.CanvasTexture | null {
  if (typeof document === "undefined") return null;
  if (cachedCaliperLogoTex) return cachedCaliperLogoTex;
  const c = document.createElement("canvas");
  c.width = 512;
  c.height = 128;
  const ctx = c.getContext("2d");
  if (!ctx) return null;
  ctx.clearRect(0, 0, c.width, c.height);
  ctx.fillStyle = "#F4F6F9";
  ctx.font = "900 54px 'Arial Black', 'Segoe UI', sans-serif";
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  const letters = "PORSCHE".split("");
  const startX = 68;
  const stepX = (c.width - 136) / (letters.length - 1);
  letters.forEach((ch, idx) => {
    ctx.fillText(ch, startX + idx * stepX, c.height / 2 + 2);
  });
  cachedCaliperLogoTex = makeCanvasTexture(c, true);
  return cachedCaliperLogoTex;
}

let cachedWheelCrest991Tex: HoodCrest991TexSet | null = null;

function getWheelCrest991Textures(onReady?: () => void): HoodCrest991TexSet | null {
  if (typeof document === "undefined") return null;
  if (cachedWheelCrest991Tex) {
    if (onReady && !cachedWheelCrest991Tex.ready) {
      cachedWheelCrest991Tex.listeners.add(onReady);
    }
    return cachedWheelCrest991Tex;
  }

  const W = 512;
  const H = 640;
  const cDiff = document.createElement("canvas");
  cDiff.width = W;
  cDiff.height = H;
  const cBump = document.createElement("canvas");
  cBump.width = W;
  cBump.height = H;
  const gd = cDiff.getContext("2d");
  const gb = cBump.getContext("2d");
  if (!gd || !gb) return null;

  // Keep transparent background so ONLY the true Porsche shield silhouette renders on the silver cap!
  gd.clearRect(0, 0, W, H);
  gb.fillStyle = "#808080";
  gb.fillRect(0, 0, W, H);

  const map = makeCanvasTexture(cDiff, true);
  map.wrapS = map.wrapT = THREE.ClampToEdgeWrapping;
  const bumpMap = makeCanvasTexture(cBump, false);
  bumpMap.wrapS = bumpMap.wrapT = THREE.ClampToEdgeWrapping;

  const entry: HoodCrest991TexSet = {
    map,
    bumpMap,
    ready: false,
    listeners: new Set(onReady ? [onReady] : []),
  };
  cachedWheelCrest991Tex = entry;

  const img = new Image();
  img.onload = () => {
    gd.clearRect(0, 0, W, H);
    gd.drawImage(img, 0, 0, W, H);
    map.needsUpdate = true;
    try {
      const id = gd.getImageData(0, 0, W, H);
      const bd = gb.createImageData(W, H);
      const src = id.data;
      const dst = bd.data;
      for (let i = 0; i < src.length; i += 4) {
        const a = src[i + 3]!;
        if (a < 20) {
          dst[i] = dst[i + 1] = dst[i + 2] = 128;
          dst[i + 3] = 255;
          continue;
        }
        const lum = Math.min(255, Math.max(0, Math.round(src[i]! * 0.45 + src[i + 1]! * 0.45 + src[i + 2]! * 0.10)));
        const h = Math.min(255, Math.max(24, Math.round(52 + lum * 0.78)));
        dst[i] = dst[i + 1] = dst[i + 2] = h;
        dst[i + 3] = 255;
      }
      gb.putImageData(bd, 0, 0);
      bumpMap.needsUpdate = true;
    } catch {
      // ignore if readback unavailable
    }
    entry.ready = true;
    for (const cb of entry.listeners) cb();
    entry.listeners.clear();
  };
  img.src = crestUrl;

  return entry;
}

/**
 * Add PR 446 Colored Porsche Crest Wheel Center Caps (7PP.601.150.A 88Z), 5x130mm chrome wheel lug bolts,
 * and crisp white "PORSCHE" caliper lettering on all four 20" Carrera S wheels & red brake calipers.
 */
function buildWheelCrestCapsAndCaliperLogos991(
  bodyScene: THREE.Object3D,
  onReady?: () => void,
): void {
  bodyScene.updateMatrixWorld(true);
  const worldToLocal = bodyScene.matrixWorld.clone().invert();
  const group = new THREE.Group();
  group.name = "Porsche991__wheel_crests_and_caliper_logos";
  group.applyMatrix4(worldToLocal);

  const crestTex = getWheelCrest991Textures(onReady);
  const capRingMat = new THREE.MeshPhysicalMaterial({
    name: "OEM_991_WheelCap_AlloyRing",
    color: new THREE.Color("#B4BCC6"),
    metalness: 0.88,
    roughness: 0.22,
    clearcoat: 0.55,
    clearcoatRoughness: 0.08,
  });
  const capFaceMat = new THREE.MeshPhysicalMaterial({
    name: "OEM_991_WheelCap_ColoredCrest",
    color: new THREE.Color("#FFFFFF"),
    map: crestTex?.map ?? null,
    bumpMap: crestTex?.bumpMap ?? null,
    bumpScale: 0.0008,
    transparent: true,
    alphaTest: 0.15,
    metalness: 0.28,
    roughness: 0.18,
    clearcoat: 1.0,
    clearcoatRoughness: 0.05,
  });
  const lugMat = new THREE.MeshStandardMaterial({
    name: "OEM_991_WheelLug_Chrome",
    color: new THREE.Color("#5E6670"),
    metalness: 0.92,
    roughness: 0.24,
  });

  // Exact measured 20" Carrera S hub centers & outer cap X planes in normalized 991.1 Car Space
  const wheels: ReadonlyArray<{ id: string; side: 1 | -1; xCap: number; y: number; z: number }> = [
    { id: "FL", side: 1, xCap: 0.8525, y: 0.3565, z: 1.2391 },
    { id: "FR", side: -1, xCap: -0.8525, y: 0.3565, z: 1.2391 },
    { id: "RL", side: 1, xCap: 0.8615, y: 0.3585, z: -1.2124 },
    { id: "RR", side: -1, xCap: -0.8626, y: 0.3585, z: -1.2124 },
  ];

  const ringGeo = new THREE.CylinderGeometry(0.037, 0.038, 0.0045, 64);
  ringGeo.rotateZ(Math.PI / 2);
  const crestPlaneGeo = new THREE.PlaneGeometry(0.044, 0.056);
  const lugGeo = new THREE.CylinderGeometry(0.0082, 0.0088, 0.012, 6);
  lugGeo.rotateZ(Math.PI / 2);

  for (const w of wheels) {
    // 1. Concave satin-silver circular wheel center cap base (7PP.601.150.A 88Z)
    const capMesh = new THREE.Mesh(ringGeo, capRingMat);
    capMesh.name = `Porsche991__wheel_cap_${w.id}`;
    capMesh.position.set(w.xCap + w.side * 0.0018, w.y, w.z);
    capMesh.userData.preserveGarageMaterial = true;
    group.add(capMesh);

    // 2. Colored Porsche Crest emblem seated cleanly on outer face of cap
    const crestMesh = new THREE.Mesh(crestPlaneGeo, capFaceMat);
    crestMesh.name = `Porsche991__wheel_crest_${w.id}`;
    crestMesh.position.set(w.xCap + w.side * 0.0046, w.y, w.z);
    crestMesh.rotation.y = w.side > 0 ? Math.PI / 2 : -Math.PI / 2;
    crestMesh.userData.preserveGarageMaterial = true;
    group.add(crestMesh);

    // 3. Five 5x130mm recessed dark-chrome hex lug bolts around hub
    const rPcd = 0.065;
    for (let k = 0; k < 5; k++) {
      const ang = (Math.PI * 2 * k) / 5 + Math.PI / 10;
      const lug = new THREE.Mesh(lugGeo, lugMat);
      lug.name = `Porsche991__wheel_lug_${w.id}_${k}`;
      lug.position.set(
        w.xCap - w.side * 0.0030,
        w.y + Math.sin(ang) * rPcd,
        w.z + Math.cos(ang) * rPcd,
      );
      lug.userData.preserveGarageMaterial = true;
      group.add(lug);
    }
  }

  // NOTE: Floating exterior caliper logo stickers removed — crisp 3D white "PORSCHE" emblems are now
  // integrated directly onto the V3 sculpted Brembo 6-pot / 4-pot calipers in `pm991-brakes` (`brakes-991.glb`),
  // which render in both Exterior and X-Ray modes!

  bodyScene.add(group);
}
