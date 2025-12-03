# 导入所需的blender模块
import bpy
import os
import glob
from bpy.props import StringProperty, FloatVectorProperty
from bpy.types import Operator, Panel
from bpy_extras import anim_utils
from mathutils import Vector, Quaternion

# 插件的基本信息
bl_info = {
    "name": "鸣渊黯潮湮灭重构",
    "author": "第九位魔神",
    "version": (1, 1),
    "blender": (3, 6, 0),
    "description": "一往无前的人，是不会被停滞不前的剑定义的。",
    "category": "Animation",
}

def delete_keyframes_by_prefix(prefix, report_func):
    """删除指定前缀骨骼的关键帧"""
    # 检查是否选中了骨架对象
    if not bpy.context.object or bpy.context.object.type != 'ARMATURE':
        report_func({'ERROR'}, "请先选择骨架")
        return 0
    
    # 获取当前选中的骨架对象
    armature = bpy.context.object
    # 检查骨架是否有动画数据
    if not armature.animation_data:
        report_func({'WARNING'}, "当前骨架没有动画数据")
        return 0
    
    # 检查骨架是否有动作
    action = armature.animation_data.action
    if not action:
        report_func({'WARNING'}, "当前骨架没有分配动作")
        return 0
    
    # 获取所有动画曲线
    slot = armature.animation_data.action_slot
    channelbag = anim_utils.action_get_channelbag_for_slot(action, slot)
    fcurves = channelbag.fcurves
    # fcurves = action.fcurves
    to_remove = []
    
    # 遍历所有动画曲线
    for fcurve in fcurves:
        data_path = fcurve.data_path
        # 跳过非骨骼动画数据
        if not data_path.startswith("pose.bones["):
            continue
        
        # 检查是否是位置、旋转或缩放属性
        if not any(prop in data_path for prop in ['location', 'rotation', 'scale']):
            continue
        
        # 从数据路径中提取骨骼名称
        bone_name = data_path.split('"')[1]
        
        # 检查骨骼名称是否以指定前缀开头
        if bone_name.startswith(prefix):
            to_remove.append(fcurve)
    
    # 删除找到的关键帧
    for fcurve in to_remove:
        while fcurve.keyframe_points:
            fcurve.keyframe_points.remove(fcurve.keyframe_points[0])
    
    # 清除指定前缀骨骼的变换
    cleared_bones_count = 0
    for bone in armature.pose.bones:
        if bone.name.startswith(prefix):
            # 重置位置
            bone.location = (0.0, 0.0, 0.0)
            # 重置旋转(四元数)
            bone.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)
            # 重置旋转(欧拉角)
            bone.rotation_euler = (0.0, 0.0, 0.0)
            # 重置缩放
            bone.scale = (1.0, 1.0, 1.0)
            cleared_bones_count += 1
    
    return len(to_remove)

    
class OBJECT_OT_delete_bone_keyframes(Operator):   #删除所有以Bone为前缀的骨骼关键帧的操作器
    bl_idname = "object.delete_bone_keyframes"
    bl_label = "清理修复骨骼动画"
    bl_options = {'REGISTER', 'UNDO'}
    
    def execute(self, context):
        count = delete_keyframes_by_prefix("Bone", self.report)
        if count > 0:
            self.report({'INFO'}, f"已删除{count}个Bone骨骼的关键帧")
        return {'FINISHED'}

class OBJECT_OT_delete_bip_keyframes(Operator):   #删除所有以Bip为前缀的骨骼关键帧的操作器
    bl_idname = "object.delete_bip_keyframes"
    bl_label = "清理修复物理动画"
    bl_options = {'REGISTER', 'UNDO'}
    
    def execute(self, context):
        count = delete_keyframes_by_prefix("Bip", self.report)
        if count > 0:
            self.report({'INFO'}, f"已删除{count}个Bip骨骼的关键帧")
        count = delete_keyframes_by_prefix("Root", self.report)
        if count > 0:
            self.report({'INFO'}, f"已删除{count}个Root骨骼的关键帧")
        return {'FINISHED'}

class OBJECT_OT_one_click_texturing(Operator):
    """一键上材质贴图的操作器"""
    bl_idname = "object.one_click_texturing"
    bl_label = "一键上材质贴图"
    bl_options = {'REGISTER', 'UNDO'}

    filepath: bpy.props.StringProperty(subtype='FILE_PATH')
    
    filter_glob: StringProperty(
        default="*.png;*.jpg;",
        options={'HIDDEN'}
    )

    def get_filepath(self):
        """获取当前文件路径下所有 .png 文件"""
        if not self.filepath:
            self.report({'ERROR'}, "请先选择材质贴图文件夹")
            return []
        else:
            # 如果已选择文件夹，则返回该文件夹下的所有 .png 文件
            folder_path = os.path.dirname(self.filepath)
            png_files = glob.glob(os.path.join(folder_path, "*.png"))
            png_names = [os.path.basename(png_file) for png_file in png_files]
            return png_names

    def apply_textures_by_mapping(mapping, folder_path, obj):
        # 后缀映射
        SUFFIX_MAP = {
            '_d': 'Base Color',
            '_n': 'Normal',
        }

        if obj.type != 'MESH':
            raise ValueError("目标对象必须是网格")

        # 遍历材质槽
        for slot in obj.material_slots:
            mat_name = slot.material.name if slot.material else None
            if not mat_name or mat_name not in mapping:
                continue

            mat = slot.material
            if not mat.use_nodes:
                mat.use_nodes = True

            nodes = mat.node_tree.nodes
            links = mat.node_tree.links

            # 获取或创建 Principled BSDF
            bsdf = next((n for n in nodes if n.type == 'BSDF_PRINCIPLED'), None)
            if not bsdf:
                bsdf = nodes.new('ShaderNodeBsdfPriffled')
                bsdf.location = (0, 0)

            # 获取或创建材质输出节点
            output_node = next((n for n in nodes if n.type == 'OUTPUT_MATERIAL'), None)
            if not output_node:
                output_node = nodes.new('ShaderNodeOutputMaterial')

            # 存储创建的贴图节点列表，方便后续排列
            texture_nodes = []

            # 获取该材质对应的贴图文件列表
            texture_files = mapping[mat_name]

            # 处理每张贴图
            tex_x = -600
            tex_y = 300
            for i, filename in enumerate(texture_files):
                filepath = os.path.join(folder_path, filename)
                if not os.path.isfile(filepath):
                    print(f"文件不存在: {filepath}")
                    continue

                # 提取后缀关键词（不区分大小写）
                base_name = os.path.splitext(filename)[0].lower()
                matched_input = None
                for suffix, input_name in SUFFIX_MAP.items():
                    if base_name.endswith(suffix):
                        matched_input = input_name
                        break

                if not matched_input:
                    print(f"未识别贴图类型（跳过）: {filename}")
                    continue

                # 加载图像
                if filepath in bpy.data.images:
                    img = bpy.data.images[filepath]
                else:
                    img = bpy.data.images.load(filepath)
                    img.alpha_mode = 'NONE'  # 确保没有透明通道

                # 创建纹理节点
                tex_node = nodes.new('ShaderNodeTexImage')
                tex_node.image = img
                tex_node.label = matched_input
                tex_node.location = (tex_x, tex_y - i * 250)
                texture_nodes.append(tex_node)

                # 只连接基础色贴图，其他贴图只创建节点不连接
                if matched_input == 'Base Color':
                    links.new(tex_node.outputs['Color'], bsdf.inputs['Base Color'])
                # 其他贴图类型只创建节点，不连接

            # 排列节点
            bsdf.location = (300, 0)
            output_node.location = (600, 0)

            # 排列贴图节点
            for i, tex_node in enumerate(texture_nodes):
                tex_node.location = (-300, 200 - i * 300)

    def execute(self, context):
        """执行上材质贴图操作"""
        if not self.filepath:
            self.report({'ERROR'}, "请先选择材质贴图文件夹")
            return {'FINISHED'}
        else:
            self.filepath = os.path.abspath(self.filepath)

        if context.object and context.object.type == 'MESH':
            self.report({'INFO'},f"图片路径{self.filepath}")
            png_names_list = self.get_filepath()
            materials_names_list = self.traverse_mesh_materials(context.object)
            mapping=(OBJECT_OT_one_click_texturing.assign_files_to_folders(png_names_list, materials_names_list))
            print(f"映射结果: {mapping}")
            OBJECT_OT_one_click_texturing.apply_textures_by_mapping(mapping, folder_path=os.path.dirname(self.filepath), obj=context.object)
            self.report({'INFO'}, "一键上材质贴图完成")
            return {'FINISHED'}
        else:
            self.report({'ERROR'}, "请先选择角色模型")
            return {'CANCELLED'}

    def invoke(self, context, event):
        # 打开文件浏览器并设置为目录选择模式
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}  # 启动模态操作
    
    def traverse_mesh_materials(self,obj):
        material_nodes = []
        """遍历网格物体的材质槽并打开材质节点"""
        if not obj.material_slots:
            print("该对象没有材质槽")
            self.report("该对象没有材质槽")
        else:
            # 遍历所有材质槽
            for i, slot in enumerate(obj.material_slots):
            # 获取材质
                mat = slot.material
                #打开材质节点
                print(f"材质名称: {mat.name}")
                mat.use_nodes = True
                material_nodes.append(mat.name)
            else:
                print("打开材质节点完毕")
        return material_nodes
    
    def assign_files_to_folders(png_names_list, materials_names_list, min_match=3):
    # 计算最长公共子串的函数
        def longest_common_substring(s1, s2):
            m = [[0] * (len(s2) + 1) for _ in range(len(s1) + 1)]
            longest_length = 0
            end_position = 0
            
            for i in range(1, len(s1) + 1):
                for j in range(1, len(s2) + 1):
                    if s1[i-1] == s2[j-1]:
                        m[i][j] = m[i-1][j-1] + 1
                        if m[i][j] > longest_length:
                            longest_length = m[i][j]
                            end_position = i
                    else:
                        m[i][j] = 0
            
            if longest_length == 0:
                return "", 0
            start_position = end_position - longest_length
            return s1[start_position:end_position], longest_length
        
        # 为每个PNG文件找到最佳匹配的素材文件夹
        assignments = {}
        
        # 遍历所有PNG文件
        for png_name in png_names_list:
            # 移除文件扩展名并转为小写
            png_base = os.path.splitext(png_name)[0].lower()
            best_material = None
            best_match_len = min_match - 1  # 初始值低于阈值
            
            # 比较所有素材文件夹
            for material_name in materials_names_list:
                material_lower = material_name.lower()
                # 计算最长公共子串
                _, match_len = longest_common_substring(png_base, material_lower)
                
                # 更新最佳匹配
                if match_len > best_match_len:
                    best_match_len = match_len
                    best_material = material_name
            
            # 如果找到符合条件的素材文件夹
            if best_material:
                if best_material not in assignments:
                    assignments[best_material] = []
                assignments[best_material].append(png_name)        
        return assignments

class OBJECT_OT_RENDER(Operator):
    bl_idname = "object.one_click_render"
    bl_label = "一键渲染"
    bl_options = {'REGISTER', 'UNDO'}

    def ________node_group(self):
        # 检查节点组是否已存在，避免重复创建
        if "一键仿鸣潮渲染" in bpy.data.node_groups:
            return bpy.data.node_groups["一键仿鸣潮渲染"]

        _______ = bpy.data.node_groups.new(type='ShaderNodeTree', name="一键仿鸣潮渲染")

        _______.color_tag = 'NONE'
        _______.description = ""
        _______.default_group_node_width = 140

        # _______ interface
        # Socket Emission
        emission_socket = _______.interface.new_socket(name="Emission", in_out='OUTPUT',
                                                       socket_type='NodeSocketShader')
        emission_socket.attribute_domain = 'POINT'

        # Socket 颜色贴图
        _____socket = _______.interface.new_socket(name="颜色贴图", in_out='INPUT', socket_type='NodeSocketColor')
        _____socket.default_value = (0.5, 0.5, 0.5, 1.0)
        _____socket.attribute_domain = 'POINT'

        # Socket 法线贴图
        _____socket_1 = _______.interface.new_socket(name="法线贴图", in_out='INPUT', socket_type='NodeSocketColor')
        _____socket_1.default_value = (0.800000011920929, 0.800000011920929, 0.800000011920929, 1.0)
        _____socket_1.attribute_domain = 'POINT'

        # Socket 阴影颜色
        _____socket_2 = _______.interface.new_socket(name="阴影颜色", in_out='INPUT', socket_type='NodeSocketColor')
        _____socket_2.default_value = (0.0, 0.0, 0.0, 1.0)
        _____socket_2.attribute_domain = 'POINT'

        # Socket 边缘光范围
        ______socket = _______.interface.new_socket(name="边缘光范围", in_out='INPUT',
                                                    socket_type='NodeSocketFloat')
        ______socket.default_value = 0.0
        ______socket.min_value = 0.0
        ______socket.max_value = 10.0
        ______socket.subtype = 'NONE'
        ______socket.attribute_domain = 'POINT'

        # Socket 边缘光强度
        ______socket_1 = _______.interface.new_socket(name="边缘光强度", in_out='INPUT',
                                                      socket_type='NodeSocketFloat')
        ______socket_1.default_value = 0.699999988079071
        ______socket_1.min_value = 0.0
        ______socket_1.max_value = 1.0
        ______socket_1.subtype = 'FACTOR'
        ______socket_1.attribute_domain = 'POINT'

        # Socket 整体亮度
        _____socket_3 = _______.interface.new_socket(name="整体亮度", in_out='INPUT', socket_type='NodeSocketFloat')
        _____socket_3.default_value = 1.5
        _____socket_3.min_value = 0.0
        _____socket_3.max_value = 10.0
        _____socket_3.subtype = 'NONE'
        _____socket_3.attribute_domain = 'POINT'

        # initialize _______ nodes
        # node 组输出
        ___ = _______.nodes.new("NodeGroupOutput")
        ___.name = "组输出"
        ___.is_active_output = True

        # node 组输入
        ____1 = _______.nodes.new("NodeGroupInput")
        ____1.name = "组输入"

        # node 几何数据
        ____ = _______.nodes.new("ShaderNodeNewGeometry")
        ____.name = "几何数据"

        # node 合并颜色
        _____1 = _______.nodes.new("ShaderNodeCombineColor")
        _____1.name = "合并颜色"
        _____1.mode = 'RGB'
        # Blue
        _____1.inputs[2].default_value = 1.0

        # node 分离颜色
        _____2 = _______.nodes.new("ShaderNodeSeparateColor")
        _____2.name = "分离颜色"
        _____2.mode = 'RGB'

        # node 混合
        __ = _______.nodes.new("ShaderNodeMix")
        __.name = "混合"
        __.blend_type = 'MIX'
        __.clamp_factor = False
        __.clamp_result = False
        __.data_type = 'VECTOR'
        __.factor_mode = 'UNIFORM'
        # Factor_Float
        __.inputs[0].default_value = 0.20000000298023224

        # node 自发光
        ____2 = _______.nodes.new("ShaderNodeEmission")
        ____2.name = "自发光"

        # node 矢量运算
        _____3 = _______.nodes.new("ShaderNodeVectorMath")
        _____3.name = "矢量运算"
        _____3.operation = 'DOT_PRODUCT'

        # node RGB
        rgb = _______.nodes.new("ShaderNodeRGB")
        rgb.name = "RGB"

        rgb.outputs[0].default_value = (0.0706062987446785, 0.0, 1.0, 1.0)
        # node 混合.001
        ___001 = _______.nodes.new("ShaderNodeMix")
        ___001.name = "混合.001"
        ___001.blend_type = 'MULTIPLY'
        ___001.clamp_factor = True
        ___001.clamp_result = False
        ___001.data_type = 'RGBA'
        ___001.factor_mode = 'UNIFORM'

        # node 混合.002
        ___002 = _______.nodes.new("ShaderNodeMix")
        ___002.name = "混合.002"
        ___002.blend_type = 'MULTIPLY'
        ___002.clamp_factor = True
        ___002.clamp_result = False
        ___002.data_type = 'RGBA'
        ___002.factor_mode = 'UNIFORM'
        # Factor_Float
        ___002.inputs[0].default_value = 0.5

        # node 矢量运算.001
        _____001 = _______.nodes.new("ShaderNodeVectorMath")
        _____001.name = "矢量运算.001"
        _____001.operation = 'DIVIDE'
        # Vector_001
        _____001.inputs[1].default_value = (0.05000000074505806, 0.05000000074505806, 0.05000000074505806)

        # node 矢量运算.002
        _____002 = _______.nodes.new("ShaderNodeVectorMath")
        _____002.name = "矢量运算.002"
        _____002.operation = 'SUBTRACT'

        # node 钳制
        ___1 = _______.nodes.new("ShaderNodeClamp")
        ___1.name = "钳制"
        ___1.clamp_type = 'RANGE'
        # Min
        ___1.inputs[1].default_value = 0.0
        # Max
        ___1.inputs[2].default_value = 1.0

        # node 矢量运算.003
        _____003 = _______.nodes.new("ShaderNodeVectorMath")
        _____003.name = "矢量运算.003"
        _____003.operation = 'SUBTRACT'
        # Vector
        _____003.inputs[0].default_value = (1.0, 1.0, 1.0)

        # node 着色器 转 RGB
        ______rgb = _______.nodes.new("ShaderNodeShaderToRGB")
        ______rgb.name = "着色器 转 RGB"

        # node 漫射 BSDF
        ___bsdf = _______.nodes.new("ShaderNodeBsdfDiffuse")
        ___bsdf.name = "漫射 BSDF"
        # Color
        ___bsdf.inputs[0].default_value = (0.800000011920929, 0.800000011920929, 0.800000011920929, 1.0)
        # Roughness
        ___bsdf.inputs[1].default_value = 0.0
        # Normal
        ___bsdf.inputs[2].default_value = (0.0, 0.0, 0.0)

        # node 颜色渐变
        _____4 = _______.nodes.new("ShaderNodeValToRGB")
        _____4.name = "颜色渐变"
        _____4.color_ramp.color_mode = 'RGB'
        _____4.color_ramp.hue_interpolation = 'NEAR'
        _____4.color_ramp.interpolation = 'LINEAR'

        # initialize color ramp elements
        _____4.color_ramp.elements.remove(_____4.color_ramp.elements[0])
        _____4_cre_0 = _____4.color_ramp.elements[0]
        _____4_cre_0.position = 0.15000000596046448
        _____4_cre_0.alpha = 1.0
        _____4_cre_0.color = (0.0, 0.0, 0.0, 1.0)

        _____4_cre_1 = _____4.color_ramp.elements.new(0.1599999964237213)
        _____4_cre_1.alpha = 1.0
        _____4_cre_1.color = (1.0, 1.0, 1.0, 1.0)

        # node 混合.003
        ___003 = _______.nodes.new("ShaderNodeMix")
        ___003.name = "混合.003"
        ___003.blend_type = 'MIX'
        ___003.clamp_factor = True
        ___003.clamp_result = False
        ___003.data_type = 'RGBA'
        ___003.factor_mode = 'UNIFORM'

        # node 混合.004
        ___004 = _______.nodes.new("ShaderNodeMix")
        ___004.name = "混合.004"
        ___004.blend_type = 'MIX'
        ___004.clamp_factor = True
        ___004.clamp_result = False
        ___004.data_type = 'RGBA'
        ___004.factor_mode = 'UNIFORM'
        # Factor_Float
        ___004.inputs[0].default_value = 0.5

        # node 几何数据.001
        _____001_1 = _______.nodes.new("ShaderNodeNewGeometry")
        _____001_1.name = "几何数据.001"

        # node 合并 XYZ
        ___xyz = _______.nodes.new("ShaderNodeCombineXYZ")
        ___xyz.name = "合并 XYZ"

        # Set locations
        ___.location = (1310.0313720703125, 0.0)
        ____1.location = (-1333.2139892578125, 0.0)
        ____.location = (-1131.2423095703125, -474.75628662109375)
        _____1.location = (-704.0958251953125, -582.4127807617188)
        _____2.location = (-861.8916015625, -631.0927124023438)
        __.location = (-539.98583984375, -376.25640869140625)
        ____2.location = (1133.2139892578125, 395.9983215332031)
        _____3.location = (-355.5631103515625, -175.3917236328125)
        rgb.location = (471.6979675292969, -39.91998291015625)
        ___001.location = (693.27783203125, 168.793701171875)
        ___002.location = (972.04345703125, 369.2484436035156)
        _____001.location = (-192.86370849609375, -124.3150634765625)
        _____002.location = (-29.1756591796875, -74.00784301757812)
        ___1.location = (142.01925659179688, -23.622467041015625)
        _____003.location = (308.5706481933594, 15.926300048828125)
        ______rgb.location = (7.467498779296875, 712.8184814453125)
        ___bsdf.location = (-167.17941284179688, 664.6583251953125)
        _____4.location = (167.76736450195312, 724.6212158203125)
        ___003.location = (695.124755859375, 412.1852111816406)
        ___004.location = (-322.9979248046875, 520.1368408203125)
        _____001_1.location = (-544.6881103515625, -134.38153076171875)
        ___xyz.location = (-782.0764770507812, -149.33236694335938)

        # Set dimensions
        ___.width, ___.height = 140.0, 100.0
        ____1.width, ____1.height = 140.0, 100.0
        ____.width, ____.height = 140.0, 100.0
        _____1.width, _____1.height = 140.0, 100.0
        _____2.width, _____2.height = 140.0, 100.0
        __.width, __.height = 140.0, 100.0
        ____2.width, ____2.height = 126.8173828125, 100.0
        _____3.width, _____3.height = 140.0, 100.0
        rgb.width, rgb.height = 140.0, 100.0
        ___001.width, ___001.height = 140.0, 100.0
        ___002.width, ___002.height = 140.0, 100.0
        _____001.width, _____001.height = 140.0, 100.0
        _____002.width, _____002.height = 140.0, 100.0
        ___1.width, ___1.height = 140.0, 100.0
        _____003.width, _____003.height = 140.0, 100.0
        ______rgb.width, ______rgb.height = 140.0, 100.0
        ___bsdf.width, ___bsdf.height = 150.0, 100.0
        _____4.width, _____4.height = 453.4073486328125, 100.0
        ___003.width, ___003.height = 140.0, 100.0
        ___004.width, ___004.height = 140.0, 100.0
        _____001_1.width, _____001_1.height = 140.0, 100.0
        ___xyz.width, ___xyz.height = 140.0, 100.0

        # initialize _______ links
        # _____4.Color -> ___003.Factor
        _______.links.new(_____4.outputs[0], ___003.inputs[0])
        # _____3.Value -> _____001.Vector
        _______.links.new(_____3.outputs[1], _____001.inputs[0])
        # _____001_1.Incoming -> _____3.Vector
        _______.links.new(_____001_1.outputs[4], _____3.inputs[0])
        # _____2.Green -> _____1.Green
        _______.links.new(_____2.outputs[1], _____1.inputs[1])
        # ___002.Result -> ____2.Color
        _______.links.new(___002.outputs[2], ____2.inputs[0])
        # ____.Normal -> __.A
        _______.links.new(____.outputs[1], __.inputs[4])
        # _____1.Color -> __.B
        _______.links.new(_____1.outputs[0], __.inputs[5])
        # ______rgb.Color -> _____4.Fac
        _______.links.new(______rgb.outputs[0], _____4.inputs[0])
        # __.Result -> _____3.Vector
        _______.links.new(__.outputs[1], _____3.inputs[1])
        # _____003.Vector -> ___001.A
        _______.links.new(_____003.outputs[0], ___001.inputs[6])
        # ___1.Result -> _____003.Vector
        _______.links.new(___1.outputs[0], _____003.inputs[1])
        # rgb.Color -> ___001.B
        _______.links.new(rgb.outputs[0], ___001.inputs[7])
        # _____2.Red -> _____1.Red
        _______.links.new(_____2.outputs[0], _____1.inputs[0])
        # ___001.Result -> ___002.B
        _______.links.new(___001.outputs[2], ___002.inputs[7])
        # _____002.Vector -> ___1.Value
        _______.links.new(_____002.outputs[0], ___1.inputs[0])
        # ___bsdf.BSDF -> ______rgb.Shader
        _______.links.new(___bsdf.outputs[0], ______rgb.inputs[0])
        # ___004.Result -> ___003.A
        _______.links.new(___004.outputs[2], ___003.inputs[6])
        # ___003.Result -> ___002.A
        _______.links.new(___003.outputs[2], ___002.inputs[6])
        # _____001.Vector -> _____002.Vector
        _______.links.new(_____001.outputs[0], _____002.inputs[0])
        # ____2.Emission -> ___.Emission
        _______.links.new(____2.outputs[0], ___.inputs[0])
        # ____1.颜色贴图 -> ___004.A
        _______.links.new(____1.outputs[0], ___004.inputs[6])
        # ____1.颜色贴图 -> ___003.B
        _______.links.new(____1.outputs[0], ___003.inputs[7])
        # ____1.法线贴图 -> _____2.Color
        _______.links.new(____1.outputs[1], _____2.inputs[0])
        # ____1.阴影颜色 -> ___004.B
        _______.links.new(____1.outputs[2], ___004.inputs[7])
        # ___xyz.Vector -> _____002.Vector
        _______.links.new(___xyz.outputs[0], _____002.inputs[1])
        # ____1.边缘光强度 -> ___001.Factor
        _______.links.new(____1.outputs[4], ___001.inputs[0])
        # ____1.边缘光范围 -> ___xyz.X
        _______.links.new(____1.outputs[3], ___xyz.inputs[0])
        # ____1.边缘光范围 -> ___xyz.Y
        _______.links.new(____1.outputs[3], ___xyz.inputs[1])
        # ____1.边缘光范围 -> ___xyz.Z
        _______.links.new(____1.outputs[3], ___xyz.inputs[2])
        # ____1.整体亮度 -> ____2.Strength
        _______.links.new(____1.outputs[5], ____2.inputs[1])
        return _______

    def execute(self, context):
        # 检查是否选中了网格对象
        if not context.object or context.object.type != 'MESH':
            self.report({'ERROR'}, "请先选择网格对象")
            return {'CANCELLED'}

        obj = context.object

        # 创建或获取节点组
        node_group = self.________node_group()

        # 遍历所有材质槽
        for slot in obj.material_slots:
            if slot.material:
                # 保存原始材质名称
                mat_name = slot.material.name

                # 创建新的渲染材质
                new_mat = bpy.data.materials.new(name=f"{mat_name}_RENDER")
                new_mat.use_nodes = True

                # 清空新材质的节点
                new_mat.node_tree.nodes.clear()

                # 添加材质输出节点
                output_node = new_mat.node_tree.nodes.new('ShaderNodeOutputMaterial')
                output_node.location = (300, 0)

                # 添加渲染节点组
                render_group = new_mat.node_tree.nodes.new('ShaderNodeGroup')
                render_group.node_tree = node_group  # 使用已创建的节点组
                render_group.location = (0, 0)

                # 连接节点
                new_mat.node_tree.links.new(render_group.outputs['Emission'], output_node.inputs['Surface'])

                # 替换材质
                slot.material = new_mat

                # 如果原始材质有节点树，尝试提取贴图
                original_mat = bpy.data.materials.get(mat_name)
                if original_mat and original_mat.use_nodes:
                    self.extract_and_connect_textures(original_mat, new_mat, render_group)

        self.report({'INFO'}, "一键渲染设置完成")
        return {'FINISHED'}

    def extract_and_connect_textures(self, original_mat, new_mat, render_group):
        """从原始材质中提取贴图并连接到新的渲染节点组"""
        if not original_mat.node_tree:
            return

        # 查找原始材质中的图像纹理节点
        image_nodes = [node for node in original_mat.node_tree.nodes if node.type == 'TEX_IMAGE']

        for img_node in image_nodes:
            if not img_node.image or not img_node.image.name:
                continue

            # 去掉扩展名后再判断贴图类型
            image_name = img_node.image.name
            # 移除常见图像扩展名
            if '.' in image_name:
                image_name_no_ext = '.'.join(image_name.split('.')[:-1])
            else:
                image_name_no_ext = image_name

            # 转为小写进行比较
            image_name_lower = image_name_no_ext.lower()

            # 颜色贴图 (_D结尾)
            if image_name_lower.endswith('_d'):
                # 连接到颜色贴图输入
                if '颜色贴图' in render_group.inputs:
                    # 在新材质中创建图像纹理节点
                    new_img_node = new_mat.node_tree.nodes.new('ShaderNodeTexImage')
                    new_img_node.image = img_node.image
                    new_img_node.location = (-300, 100)

                    # 连接到渲染节点组
                    new_mat.node_tree.links.new(new_img_node.outputs['Color'], render_group.inputs['颜色贴图'])

            # 法线贴图 (_N结尾)
            elif image_name_lower.endswith('_n'):
                # 连接到法线贴图输入
                if '法线贴图' in render_group.inputs:
                    # 在新材质中创建图像纹理节点
                    new_img_node = new_mat.node_tree.nodes.new('ShaderNodeTexImage')
                    new_img_node.image = img_node.image
                    new_img_node.location = (-300, -100)

                    # 连接到渲染节点组
                    new_mat.node_tree.links.new(new_img_node.outputs['Color'], render_group.inputs['法线贴图'])

def execute(self, context):
    # 检查是否选中了网格对象
    if not context.object or context.object.type != 'MESH':
        self.report({'ERROR'}, "请先选择网格对象")
        return {'CANCELLED'}

    obj = context.object

    # 遍历所有材质槽
    for slot in obj.material_slots:
        if slot.material:
            # 保存原始材质名称
            mat_name = slot.material.name

            # 创建新的渲染材质
            new_mat = bpy.data.materials.new(name=f"{mat_name}_RENDER")
            new_mat.use_nodes = True

            # 清空新材质的节点
            new_mat.node_tree.nodes.clear()

            # 添加材质输出节点
            output_node = new_mat.node_tree.nodes.new('ShaderNodeOutputMaterial')
            output_node.location = (300, 0)

            # 添加渲染节点组
            render_group = new_mat.node_tree.nodes.new('ShaderNodeGroup')
            render_group.node_tree = self._______  # 使用已创建的节点组
            render_group.location = (0, 0)

            # 连接节点
            new_mat.node_tree.links.new(render_group.outputs['Emission'], output_node.inputs['Surface'])

            # 替换材质
            slot.material = new_mat

            # 如果原始材质有节点树，尝试提取贴图
            original_mat = bpy.data.materials.get(mat_name)
            if original_mat and original_mat.use_nodes:
                self.extract_and_connect_textures(original_mat, new_mat, render_group)

    self.report({'INFO'}, "一键渲染设置完成")
    return {'FINISHED'}

def extract_and_connect_textures(self, original_mat, new_mat, render_group):
    """从原始材质中提取贴图并连接到新的渲染节点组"""
    if not original_mat.node_tree:
        return

    # 查找原始材质中的图像纹理节点
    image_nodes = [node for node in original_mat.node_tree.nodes if node.type == 'TEX_IMAGE']

    for img_node in image_nodes:
        if not img_node.image or not img_node.image.name:
            continue

        # 去掉扩展名后再判断贴图类型
        image_name = img_node.image.name
        # 移除常见图像扩展名
        if '.' in image_name:
            image_name_no_ext = '.'.join(image_name.split('.')[:-1])
        else:
            image_name_no_ext = image_name

        # 转为小写进行比较
        image_name_lower = image_name_no_ext.lower()

        # 颜色贴图 (_D结尾)
        if image_name_lower.endswith('_d'):
            # 连接到颜色贴图输入
            if '颜色贴图' in render_group.inputs:
                # 在新材质中创建图像纹理节点
                new_img_node = new_mat.node_tree.nodes.new('ShaderNodeTexImage')
                new_img_node.image = img_node.image
                new_img_node.location = (-300, 100)

                # 连接到渲染节点组
                new_mat.node_tree.links.new(new_img_node.outputs['Color'], render_group.inputs['颜色贴图'])

        # 法线贴图 (_N结尾)
        elif image_name_lower.endswith('_n'):
            # 连接到法线贴图输入
            if '法线贴图' in render_group.inputs:
                # 在新材质中创建图像纹理节点
                new_img_node = new_mat.node_tree.nodes.new('ShaderNodeTexImage')
                new_img_node.image = img_node.image
                new_img_node.location = (-300, -100)

                # 连接到渲染节点组
                new_mat.node_tree.links.new(new_img_node.outputs['Color'], render_group.inputs['法线贴图'])


class OBJECT_OT_ADD_PHYSICS(Operator):
    bl_idname = "object.add_physics"
    bl_label = "一键物理"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):

        armature = bpy.context.active_object

        # 获取所有以"bone"为前缀的骨骼
        bones = [bone for bone in armature.pose.bones if bone.name.startswith("Bone")]

        bone_list = []

        for bone in bones:
            children = []
            for child in bones:
                if child.parent == bone:
                    children.append(child)

            if len(children) == 1:
                constraint = bone.constraints.new(type='DAMPED_TRACK')
                constraint.target = armature
                constraint.subtarget = children[0].name
                constraint.influence = 0.75
                bone_list.append((bone.name, constraint.name))

        start = bpy.data.scenes["Scene"].frame_start
        end = bpy.data.scenes["Scene"].frame_end
        bpy.ops.nla.bake(frame_start=start, frame_end=end, visual_keying=True, use_current_action=True, bake_types={'POSE'})

        for bone_name, constraints_name in bone_list:

            add_bone = armature.pose.bones.get(bone_name)
            add_bone.constraints.remove(add_bone.constraints[constraints_name])
        self.report({'INFO'}, "物理烘焙已完成")
        return {"FINISHED"}


class OBJECT_OT_clean_shape_key(Operator):
    """清除形态键关键帧的操作器"""
    bl_idname = "object.clean_shape_key"
    bl_label = "清除形态键关键帧"
    bl_options = {'REGISTER', 'UNDO'}
    
    def execute(self, context):
        # 检查是否选中了网格对象
        if not context.object or context.object.type != 'MESH':
            self.report({'ERROR'}, "请先选择网格对象")
            return {'CANCELLED'}
        
        obj = context.object
        
        # 检查对象是否有形态键
        if not obj.data.shape_keys:
            self.report({'WARNING'}, "当前对象没有形态键")
            return {'CANCELLED'}
        
        shape_keys = obj.data.shape_keys
        
        # 检查形态键是否有动画数据
        if not shape_keys.animation_data:
            self.report({'WARNING'}, "当前形态键没有动画数据")
            return {'CANCELLED'}
        
        # 检查是否有动作
        if not shape_keys.animation_data.action:
            self.report({'WARNING'}, "当前形态键没有动作")
            return {'CANCELLED'}
        
        action = shape_keys.animation_data.action
        
        # 获取所有形态键相关的动画曲线
        slot = shape_keys.animation_data.action_slot
        channelbag = anim_utils.action_get_channelbag_for_slot(action, slot)
        fcurves = channelbag.fcurves

        fcurves_to_remove = []
        for fcurve in fcurves:
            # 检查是否是形态键相关的数据路径
            if fcurve.data_path.startswith("key_blocks["):
                fcurves_to_remove.append(fcurve)
        
        # 删除找到的动画曲线
        for fcurve in fcurves_to_remove:
            fcurves.remove(fcurve)
        
        if fcurves_to_remove:
            self.report({'INFO'}, f"已清除 {len(fcurves_to_remove)} 个形态键关键帧")
        else:
            self.report({'INFO'}, "未找到形态键关键帧")
        
        # 将所有形态键的值归零
        for shape_key_block in shape_keys.key_blocks:
            shape_key_block.value = 0.0
        
        # 更新视图
        bpy.context.view_layer.update()
        
        return {'FINISHED'}


class OBJECT_OT_add_offset_to_bone_keyframes(Operator):
    """给选中骨骼的所有关键帧位置添加偏移值的操作器"""
    bl_idname = "object.add_offset_to_bone_keyframes"
    bl_label = "应用骨骼关键帧偏移"
    bl_options = {'REGISTER', 'UNDO'}
    
    # 定义三个浮点数属性，分别对应X、Y、Z轴的偏移值
    offset: FloatVectorProperty(
        name="偏移值",
        description="要添加到骨骼关键帧位置的偏移值",
        default=(0.0, 0.0, 0.0),
        subtype='XYZ'
    )
    
    @classmethod
    def poll(cls, context):
        # 只有在选中骨架且处于姿态模式时才启用该操作器
        return (context.object and 
                context.object.type == 'ARMATURE' and 
                context.mode == 'POSE' and
                context.selected_pose_bones)
    
    def execute(self, context):
        # 检查是否选中了骨架对象
        if not context.object or context.object.type != 'ARMATURE':
            self.report({'ERROR'}, "请先选择骨架")
            return {'CANCELLED'}
        
        # 获取当前选中的骨架对象
        armature = context.object
        
        # 检查是否有选中的骨骼
        if not context.selected_pose_bones:
            self.report({'ERROR'}, "请先选择骨骼")
            return {'CANCELLED'}
        
        # 获取选中的骨骼
        selected_bones = context.selected_pose_bones
        
        # 检查骨架是否有动画数据
        if not armature.animation_data:
            self.report({'WARNING'}, "当前骨架没有动画数据")
            return {'CANCELLED'}
        
        # 检查骨架是否有动作
        action = armature.animation_data.action
        if not action:
            self.report({'WARNING'}, "当前骨架没有分配动作")
            return {'CANCELLED'}
        
        # 获取所有动画曲线
        slot = armature.animation_data.action_slot
        channelbag = anim_utils.action_get_channelbag_for_slot(action, slot)
        fcurves = channelbag.fcurves
        # fcurves = action.fcurves
        
        # 统计修改的关键帧数量
        modified_keyframes = 0
        
        # 遍历所有选中的骨骼
        for bone in selected_bones:
            bone_name = bone.name
            
            # 遍历所有动画曲线
            for fcurve in fcurves:
                data_path = fcurve.data_path
                
                # 检查是否是当前骨骼的位置属性动画曲线
                if (data_path.startswith(f'pose.bones["{bone_name}"].location')):
                    # 获取数组索引（对应X、Y、Z轴）
                    array_index = fcurve.array_index
                    
                    # 遍历所有关键帧点
                    for keyframe in fcurve.keyframe_points:
                        # 添加对应的偏移值
                        keyframe.co.y += self.offset[array_index]
                        modified_keyframes += 1
                    
                    # 更新曲线
                    fcurve.update()
        
        # 清空场景中的偏移值属性
        context.scene.bone_keyframe_offset = (0.0, 0.0, 0.0)
        
        if modified_keyframes > 0:
            # 更新视图
            bpy.context.view_layer.update()
            self.report({'INFO'}, f"已修改 {modified_keyframes} 个关键帧")
        else:
            self.report({'WARNING'}, "未找到选中骨骼的位置关键帧")
        
        return {'FINISHED'}


class OBJECT_OT_EYES_RIG(Operator):
    bl_idname = "object.eyes_rig"
    bl_label = "添加眼部骨骼"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        # 检查是否选中了骨架对象
        if not context.object or context.object.type != 'ARMATURE':
            self.report({'ERROR'}, "请先选择骨架")
            return {'CANCELLED'}

        armature = context.object

        # 获取所有网格对象
        mesh_objects = [obj for obj in context.scene.objects if obj.type == 'MESH' and obj.parent == armature]

        if not mesh_objects:
            self.report({'ERROR'}, "未找到骨架的子网格对象")
            return {'CANCELLED'}

        # 查找包含eye名称的材质和对应的网格
        eye_meshes = []
        eye_materials = []  # 记录eye材质索引

        for mesh_obj in mesh_objects:
            for i, slot in enumerate(mesh_obj.material_slots):
                if slot.material and "eye" in slot.material.name.lower():
                    eye_meshes.append(mesh_obj)
                    eye_materials.append(i)  # 记录材质索引
                    break

        if not eye_meshes:
            self.report({'ERROR'}, "未找到包含eye材质的网格对象")
            return {'CANCELLED'}

        # 切换到对象模式
        bpy.ops.object.mode_set(mode='OBJECT')

        # 选择第一个包含eye材质的网格对象
        eye_mesh = eye_meshes[0]
        eye_mat_index = eye_materials[0]

        # 选择并激活眼部网格对象
        context.view_layer.objects.active = eye_mesh
        eye_mesh.select_set(True)

        # 进入编辑模式
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_mode(use_extend=False, use_expand=False, type='FACE')

        # 选择使用eye材质的所有面
        bpy.ops.mesh.select_all(action='DESELECT')
        bpy.ops.object.mode_set(mode='OBJECT')

        # 选择使用eye材质的面
        for poly in eye_mesh.data.polygons:
            if poly.material_index == eye_mat_index:
                poly.select = True

        if bpy.context.active_object.mode != 'EDIT':
            bpy.ops.object.mode_set(mode='EDIT')

        # 分离选中的面
        bpy.ops.mesh.separate(type='SELECTED')

        # 回到对象模式
        bpy.ops.object.mode_set(mode='OBJECT')
        # 获取分离后的网格对象
        separated_objects = [obj for obj in context.selected_objects if obj.type == 'MESH' and obj != armature]

        if len(separated_objects) < 2:
            self.report({'ERROR'}, "眼部网格分离失败")
            return {'CANCELLED'}

        original_obj = None
        eye_obj = None

        if len(separated_objects[0].data.vertices) < len(separated_objects[1].data.vertices):
            eye_obj = separated_objects[0]
            original_obj = separated_objects[1]
        else:
            eye_obj = separated_objects[1]
            original_obj = separated_objects[0]

        # 重新选择eye对象
        bpy.ops.object.select_all(action='DESELECT')
        context.view_layer.objects.active = eye_obj
        eye_obj.select_set(True)

        # 进入编辑模式，根据X轴坐标正负分离
        bpy.ops.object.mode_set(mode='EDIT')

        # 取消所有选择
        bpy.ops.mesh.select_all(action='DESELECT')

        # 切换到面选择模式
        bpy.ops.mesh.select_mode(type='FACE')

        # 计算每个面的中心世界坐标并根据X轴正负分离
        right_eye_faces = []
        left_eye_faces = []

        # 收集面索引
        for face in eye_obj.data.polygons:
            # 计算面的中心世界坐标
            face_center = eye_obj.matrix_world @ face.center
            if face_center.x >= 0:  # 右侧（X轴正方向）
                right_eye_faces.append(face.index)
            else:  # 左侧（X轴负方向）
                left_eye_faces.append(face.index)

        # 选择左侧眼睛面
        bpy.ops.object.mode_set(mode='OBJECT')
        for face_idx in left_eye_faces:
            eye_obj.data.polygons[face_idx].select = True

        bpy.ops.object.mode_set(mode='EDIT')
        # 扩展选择到所有相连的面
        bpy.ops.mesh.select_linked(delimit=set())
        bpy.ops.object.mode_set(mode='OBJECT')

        # 分离左侧眼睛
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.separate(type='SELECTED')
        bpy.ops.object.mode_set(mode='OBJECT')

        # 获取分离后的眼睛网格对象
        # 重新获取当前选中的所有对象（排除骨架）
        all_selected = [obj for obj in context.selected_objects if obj != armature]
        eye_objects = [obj for obj in all_selected if obj.type == 'MESH']

        # 如果分离后对象数量不是3个（原始对象+左右眼对象），则使用另一种方法
        if len(eye_objects) != 3:
            # 回退到使用所有子网格对象
            eye_objects = [obj for obj in armature.children if obj.type == 'MESH']

        # 确保我们有至少两个眼部网格对象
        if len(eye_objects) < 2:
            self.report({'ERROR'}, "眼部网格分离后对象不足两个")
            return {'CANCELLED'}

        # 计算对象的几何中心来确定左右眼
        obj_centers = []
        for obj in eye_objects:
            # 计算几何中心
            center = Vector((0.0, 0.0, 0.0))
            for vert in obj.data.vertices:
                center += obj.matrix_world @ vert.co
            center /= len(obj.data.vertices)
            obj_centers.append((obj, center))

        # 按X坐标排序确定左右眼
        obj_centers.sort(key=lambda x: x[1].x)

        # 右眼应该是X坐标较小的，左眼是X坐标较大的
        right_eye_obj, right_eye_center = obj_centers[0]
        left_eye_obj, left_eye_center = obj_centers[-1]

        # 重命名形态键并添加后缀
        required_shape_keys = ["Pupil_Up", "Pupil_Down", "Pupil_R", "Pupil_L"]

        # 处理右眼
        if right_eye_obj.data.shape_keys:
            for key_name in required_shape_keys:
                # 查找原始形态键
                for shape_key in right_eye_obj.data.shape_keys.key_blocks:
                    if shape_key.name == key_name:
                        # 重命名为带.R后缀
                        shape_key.name = key_name + ".R"
                        break

        # 处理左眼
        if left_eye_obj.data.shape_keys:
            for key_name in required_shape_keys:
                # 查找原始形态键
                for shape_key in left_eye_obj.data.shape_keys.key_blocks:
                    if shape_key.name == key_name:
                        # 重命名为带.L后缀
                        shape_key.name = key_name + ".L"
                        break

        # 合并所有子网格
        # 收集所有子网格对象
        child_meshes = [obj for obj in armature.children if obj.type == 'MESH']

        if len(child_meshes) > 1:
            # 选择所有子网格
            bpy.ops.object.mode_set(mode='OBJECT')
            bpy.ops.object.select_all(action='DESELECT')

            for obj in child_meshes:
                obj.select_set(True)

            # 设置活动对象为第一个网格
            context.view_layer.objects.active = child_meshes[0]

            # 合并所有选中的网格
            bpy.ops.object.join()

        # 获取合并后的对象
        merged_obj = context.view_layer.objects.active

        # 切换回骨架对象
        bpy.ops.object.mode_set(mode='OBJECT')
        context.view_layer.objects.active = armature
        armature.select_set(True)

        # 进入编辑模式
        bpy.ops.object.mode_set(mode='EDIT')

        # 查找名称包含"head"的骨骼作为父级骨骼
        head_bone = None
        for bone in armature.data.edit_bones:
            if "head" in bone.name.lower():
                head_bone = bone
                break

        if not head_bone:
            self.report({'ERROR'}, "未找到名称包含'head'的骨骼")
            bpy.ops.object.mode_set(mode='OBJECT')
            return {'CANCELLED'}

        # 创建两个眼部骨骼，分别命名为eye_R和eye_L
        # 创建右眼骨骼
        right_eye_bone = armature.data.edit_bones.new("eye_R")
        right_eye_bone.parent = head_bone
        # 设置骨骼位置（头部在眼球中心，尾部在眼球前方）
        right_eye_bone.head = right_eye_center
        right_eye_bone.tail = (right_eye_center.x, right_eye_center.y - 0.1, right_eye_center.z)

        # 创建左眼骨骼
        left_eye_bone = armature.data.edit_bones.new("eye_L")
        left_eye_bone.parent = head_bone
        # 设置骨骼位置（头部在眼球中心，尾部在眼球前方）
        left_eye_bone.head = left_eye_center
        left_eye_bone.tail = (left_eye_center.x, left_eye_center.y - 0.1, left_eye_center.z)

        bpy.ops.object.mode_set(mode='POSE')

        # 为带后缀的形态键添加驱动
        if merged_obj and merged_obj.data.shape_keys:
            # 右眼驱动
            right_eye_pose_bone = armature.pose.bones.get("eye_R")
            if right_eye_pose_bone:
                # Pupil_Up.R 驱动 (X旋转, 表达式: var*5)
                try:
                    pupil_up_r = merged_obj.data.shape_keys.key_blocks["Pupil_Up.R"]
                    driver = pupil_up_r.driver_add("value").driver
                    driver.type = 'SCRIPTED'
                    driver.expression = "var*5"

                    var = driver.variables.new()
                    var.name = "var"
                    var.type = 'TRANSFORMS'

                    target = var.targets[0]
                    target.id = armature
                    target.bone_target = "eye_R"
                    target.transform_type = 'ROT_X'
                    target.transform_space = 'LOCAL_SPACE'
                except KeyError:
                    pass

                # Pupil_Down.R 驱动 (X旋转, 表达式: var*-5)
                try:
                    pupil_down_r = merged_obj.data.shape_keys.key_blocks["Pupil_Down.R"]
                    driver = pupil_down_r.driver_add("value").driver
                    driver.type = 'SCRIPTED'
                    driver.expression = "var*-5"

                    var = driver.variables.new()
                    var.name = "var"
                    var.type = 'TRANSFORMS'

                    target = var.targets[0]
                    target.id = armature
                    target.bone_target = "eye_R"
                    target.transform_type = 'ROT_X'
                    target.transform_space = 'LOCAL_SPACE'
                except KeyError:
                    pass

                # Pupil_R.R 驱动 (Z旋转, 表达式: var*-5)
                try:
                    pupil_r_r = merged_obj.data.shape_keys.key_blocks["Pupil_R.R"]
                    driver = pupil_r_r.driver_add("value").driver
                    driver.type = 'SCRIPTED'
                    driver.expression = "var*-5"

                    var = driver.variables.new()
                    var.name = "var"
                    var.type = 'TRANSFORMS'

                    target = var.targets[0]
                    target.id = armature
                    target.bone_target = "eye_R"
                    target.transform_type = 'ROT_Z'
                    target.transform_space = 'LOCAL_SPACE'
                except KeyError:
                    pass

                # Pupil_L.R 驱动 (Z旋转, 表达式: var*5)
                try:
                    pupil_l_r = merged_obj.data.shape_keys.key_blocks["Pupil_L.R"]
                    driver = pupil_l_r.driver_add("value").driver
                    driver.type = 'SCRIPTED'
                    driver.expression = "var*5"

                    var = driver.variables.new()
                    var.name = "var"
                    var.type = 'TRANSFORMS'

                    target = var.targets[0]
                    target.id = armature
                    target.bone_target = "eye_R"
                    target.transform_type = 'ROT_Z'
                    target.transform_space = 'LOCAL_SPACE'
                except KeyError:
                    pass

            # 左眼驱动
            left_eye_pose_bone = armature.pose.bones.get("eye_L")
            if left_eye_pose_bone:
                # Pupil_Up.L 驱动 (X旋转, 表达式: var*5)
                try:
                    pupil_up_l = merged_obj.data.shape_keys.key_blocks["Pupil_Up.L"]
                    driver = pupil_up_l.driver_add("value").driver
                    driver.type = 'SCRIPTED'
                    driver.expression = "var*5"

                    var = driver.variables.new()
                    var.name = "var"
                    var.type = 'TRANSFORMS'

                    target = var.targets[0]
                    target.id = armature
                    target.bone_target = "eye_L"
                    target.transform_type = 'ROT_X'
                    target.transform_space = 'LOCAL_SPACE'
                except KeyError:
                    pass

                # Pupil_Down.L 驱动 (X旋转, 表达式: var*-5)
                try:
                    pupil_down_l = merged_obj.data.shape_keys.key_blocks["Pupil_Down.L"]
                    driver = pupil_down_l.driver_add("value").driver
                    driver.type = 'SCRIPTED'
                    driver.expression = "var*-5"

                    var = driver.variables.new()
                    var.name = "var"
                    var.type = 'TRANSFORMS'

                    target = var.targets[0]
                    target.id = armature
                    target.bone_target = "eye_L"
                    target.transform_type = 'ROT_X'
                    target.transform_space = 'LOCAL_SPACE'
                except KeyError:
                    pass

                # Pupil_R.L 驱动 (Z旋转, 表达式: var*-5)
                try:
                    pupil_r_l = merged_obj.data.shape_keys.key_blocks["Pupil_R.L"]
                    driver = pupil_r_l.driver_add("value").driver
                    driver.type = 'SCRIPTED'
                    driver.expression = "var*-5"

                    var = driver.variables.new()
                    var.name = "var"
                    var.type = 'TRANSFORMS'

                    target = var.targets[0]
                    target.id = armature
                    target.bone_target = "eye_L"
                    target.transform_type = 'ROT_Z'
                    target.transform_space = 'LOCAL_SPACE'
                except KeyError:
                    pass

                # Pupil_L.L 驱动 (Z旋转, 表达式: var*5)
                try:
                    pupil_l_l = merged_obj.data.shape_keys.key_blocks["Pupil_L.L"]
                    driver = pupil_l_l.driver_add("value").driver
                    driver.type = 'SCRIPTED'
                    driver.expression = "var*5"

                    var = driver.variables.new()
                    var.name = "var"
                    var.type = 'TRANSFORMS'

                    target = var.targets[0]
                    target.id = armature
                    target.bone_target = "eye_L"
                    target.transform_type = 'ROT_Z'
                    target.transform_space = 'LOCAL_SPACE'
                except KeyError:
                    pass

        # 删除合并后对象的原始形态键（不带后缀的）
        if merged_obj and merged_obj.data.shape_keys:
            # 删除原始的4个眼部形态键
            shape_keys_to_remove = ["Pupil_Up", "Pupil_Down", "Pupil_R", "Pupil_L"]
            # 收集需要删除的形态键
            keys_to_remove = []
            for shape_key in merged_obj.data.shape_keys.key_blocks:
                if shape_key.name in shape_keys_to_remove:
                    keys_to_remove.append(shape_key)

            # 删除形态键
            for key in keys_to_remove:
                merged_obj.shape_key_remove(key)

        # 切换到对象模式并选择骨架
        bpy.ops.object.mode_set(mode='OBJECT')
        bpy.ops.object.select_all(action='DESELECT')
        context.view_layer.objects.active = armature
        armature.select_set(True)

        self.report({'INFO'}, "成功添加眼部骨骼并设置驱动")
        return {'FINISHED'}



class WM_OT_OpenURL(Operator):
    bl_idname = "wm.open_url"
    bl_label = "前往视频教程"

    url: bpy.props.StringProperty(name="URL", description="要打开的网址",default="https://www.bilibili.com/video/BV1vHeUzwEb7/")

    def execute(self, context):
        # 使用内置操作符打开网址
        bpy.ops.wm.url_open(url=self.url)
        return {'FINISHED'}


class OBJECT_OT_optimize_bone_display(Operator):
    """优化骨骼显示的操作器"""
    bl_idname = "object.optimize_bone_display"
    bl_label = "优化骨骼"
    bl_options = {'REGISTER', 'UNDO'}

    # 定义需要显示的骨骼名称列表（写死在代码内）
    visible_bones = ['Root', 'Bip001Pelvis', 'Bip001Spine', 'Bip001Spine1', 'Bip001Spine2', 'Bip001Neck', 'Bip001Head',
                     'Bip001LClavicle', 'Bip001LUpperArm', 'Bip001LForearm', 'Bip001LHand', 'Bip001LFinger0',
                     'Bip001LFinger01', 'Bip001LFinger02', 'Bip001LFinger1', 'Bip001LFinger11', 'Bip001LFinger12',
                     'Bip001LFinger2', 'Bip001LFinger21', 'Bip001LFinger22', 'Bip001LFinger3', 'Bip001LFinger31',
                     'Bip001LFinger32', 'Bip001LFinger4', 'Bip001LFinger41', 'Bip001LFinger42', 'Bip001RClavicle',
                     'Bip001RUpperArm', 'Bip001RForearm', 'Bip001RHand', 'Bip001RFinger0', 'Bip001RFinger01',
                     'Bip001RFinger02', 'Bip001RFinger1', 'Bip001RFinger11', 'Bip001RFinger12', 'Bip001RFinger2',
                     'Bip001RFinger21', 'Bip001RFinger22', 'Bip001RFinger3', 'Bip001RFinger31', 'Bip001RFinger32',
                     'Bip001RFinger4', 'Bip001RFinger41', 'Bip001RFinger42', 'Bip001LThigh', 'Bip001LCalf',
                     'Bip001LFoot', 'Bip001LToe0', 'Bip001RThigh', 'Bip001RCalf', 'Bip001RFoot', 'Bip001RToe0', 'eye_L', 'eye_R']

    def execute(self, context):
        # 检查是否选中了骨架对象
        if not context.object or context.object.type != 'ARMATURE':
            self.report({'ERROR'}, "请先选择骨架")
            return {'CANCELLED'}

        # 获取当前选中的骨架对象
        armature = context.object

        # 记录当前模式
        current_mode = context.mode

        # 重置所有骨骼的显示颜色为默认配色
        if current_mode == 'POSE':
            bpy.ops.object.mode_set(mode='POSE')
            for bone in armature.pose.bones:
                bone.color.palette = 'DEFAULT'
        else:
            # 如果不在姿态模式，切换到姿态模式进行颜色重置
            bpy.ops.object.mode_set(mode='POSE')
            for bone in armature.pose.bones:
                bone.color.palette = 'DEFAULT'
            # 恢复原来的模式
            if current_mode == 'EDIT_ARMATURE':
                bpy.ops.object.mode_set(mode='EDIT')
            else:
                bpy.ops.object.mode_set(mode='OBJECT')

        # 再次切换到编辑模式以修改骨骼结构
        bpy.ops.object.mode_set(mode='EDIT')

        # 获取编辑骨骼
        edit_bones = armature.data.edit_bones

        # 调整骨骼尾部位置
        adjusted_count = 0
        for bone in edit_bones:
            # 只处理可见骨骼列表中的骨骼
            if bone.name in self.visible_bones:
                # 获取该骨骼的所有直接子骨骼中可见的骨骼
                children = [b for b in edit_bones if b.parent == bone and b.name in self.visible_bones]

                # 如果只有一个可见子骨骼，则将父骨骼尾部对齐到子骨骼头部
                if len(children) == 1:
                    child_bone = children[0]
                    # 保存原始尾部位置用于比较
                    old_tail = bone.tail.copy()
                    bone.tail = child_bone.head.copy()
                    # 检查是否真的发生了变化
                    if (bone.tail - old_tail).length > 1e-6:
                        adjusted_count += 1
                        print(f"调整骨骼 {bone.name} 的尾部位置")

        # 切换回原来的模式
        if current_mode == 'EDIT_ARMATURE':
            bpy.ops.object.mode_set(mode='EDIT')
        else:
            bpy.ops.object.mode_set(mode='POSE')

        # 设置所有骨骼的显示类型为八面锥
        armature.data.display_type = 'OCTAHEDRAL'

        # 不显示骨骼名称
        armature.data.show_names = False

        # 只在姿态模式下执行隐藏骨骼操作
        if context.mode == 'POSE':
            # 遍历所有姿态骨骼
            hidden_count = 0
            for bone in armature.pose.bones:
                # 如果骨骼名称不在可见列表中，则隐藏它
                if bone.name not in self.visible_bones:
                    armature.data.bones[bone.name].hide = True
                    hidden_count += 1
                else:
                    # 确保列表中的骨骼是可见的
                    armature.data.bones[bone.name].hide = False

            self.report({'INFO'},
                        f"隐藏 {hidden_count} 根骨骼，显示 {len(self.visible_bones)} 根骨骼，调整了 {adjusted_count} 根骨骼")
        else:
            self.report({'INFO'}, f"调整了 {adjusted_count} 根骨骼的尾部位置")

        # 强制更新视图
        bpy.context.view_layer.update()
        bpy.ops.object.mode_set(mode='OBJECT')

        return {'FINISHED'}


class OBJECT_OT_UNBEND(Operator):
    bl_idname = "object.unbend_hand"
    bl_label = "拉直手部骨骼"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        # 获取当前骨架对象
        armature = context.object

        bpy.ops.object.mode_set(mode='POSE')

        # 获取所有名称包含"Finger"的骨骼
        finger_bones = [bone for bone in armature.pose.bones if "Finger" in bone.name]

        # 记录处理的骨骼
        processed_count = 0

        # 遍历所有手指骨骼
        for bone in finger_bones:
            # 检查是否有父骨骼且父骨骼也包含"Finger"
            if bone.parent and "Finger" in bone.parent.name:
                # 添加复制旋转约束
                copy_rotation = bone.constraints.new('COPY_ROTATION')
                copy_rotation.target = armature
                copy_rotation.subtarget = bone.parent.name
                copy_rotation.use_x = True
                copy_rotation.use_y = True
                copy_rotation.use_z = True
                copy_rotation.mix_mode = 'REPLACE'

                # 更新视图以确保约束生效
                bpy.context.view_layer.update()

                # 应用约束
                try:
                    # 取消所有选择
                    bpy.ops.pose.select_all(action='DESELECT')

                    # 选择当前骨骼
                    bone.bone.select = True
                    armature.data.bones.active = bone.bone

                    # 应用约束
                    bpy.ops.constraint.apply(constraint=copy_rotation.name, owner='BONE')

                    processed_count += 1

                except Exception as e:
                    self.report({'WARNING'}, f"应用约束到骨骼 {bone.name} 时出错: {str(e)}")

        # 获取所有受该骨架影响的网格对象
        mesh_objects = [obj for obj in context.scene.objects if obj.parent == armature and obj.type == 'MESH']

        # 为每个网格对象应用骨骼修改器为形态键
        for mesh_obj in mesh_objects:
            # 查找骨骼修改器
            for modifier in mesh_obj.modifiers:
                if modifier.type == 'ARMATURE' and modifier.object == armature:
                    # 切换到对象模式
                    bpy.ops.object.mode_set(mode='OBJECT')

                    # 设置当前网格为活动对象
                    context.view_layer.objects.active = mesh_obj

                    # 应用骨骼修改器为形态键
                    try:
                        bpy.ops.object.modifier_apply_as_shapekey(keep_modifier=True, modifier=modifier.name)
                        self.report({'INFO'}, f"已将骨骼修改器 '{modifier.name}' 应用为形态键")
                    except Exception as e:
                        self.report({'WARNING'}, f"应用骨骼修改器为形态键时出错: {str(e)}")

                    break  # 每个对象只处理一个骨骼修改器

        # 将所有新创建的形态键值设为1
        for mesh_obj in mesh_objects:
            if mesh_obj.data.shape_keys and mesh_obj.data.shape_keys.key_blocks:
                # 获取最新创建的形态键（通常是最后一个）
                latest_shape_key = mesh_obj.data.shape_keys.key_blocks[-1]
                latest_shape_key.value = 1.0

        # 切换回对象模式
        bpy.ops.object.mode_set(mode='OBJECT')

        # 强制刷新场景
        bpy.context.view_layer.update()

        # 选中骨架并进入姿态模式，将当前姿态设为静置姿态
        bpy.ops.object.select_all(action='DESELECT')
        context.view_layer.objects.active = armature
        armature.select_set(True)
        bpy.ops.object.mode_set(mode='POSE')
        bpy.ops.pose.armature_apply(selected=False)

        self.report({'INFO'}, f"已拉直 {processed_count} 根手指骨骼")
        return {'FINISHED'}


class VIEW3D_PT_BoneDisplayOptimizer(Panel):
    bl_label = "骨骼"
    bl_idname = "VIEW3D_PT_bone_display_optimizer"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "鸣渊黯潮湮灭重构"

    def draw(self, context):
        layout = self.layout

        # 只在选中骨架时显示面板
        if context.object and context.object.type == 'ARMATURE':
            # 显示骨架状态信息
            row = layout.row()
            row.label(text=f"当前骨架: {context.object.name}", icon='ARMATURE_DATA')

            # 添加优化骨骼按钮
            row = layout.row()
            row.operator("object.optimize_bone_display",
                         text="优化骨骼",
                         icon='MODIFIER_ON')

            row = layout.row()
            row.operator("object.eyes_rig",
                         text="添加眼部绑定",
                         icon='MODIFIER_ON')

            row = layout.row()
            row.operator("object.unbend_hand",
                         text="拉直手部骨骼",
                         icon='MODIFIER_ON')
        else:
            layout.label(text="请先选择骨架", icon='ERROR')


class VIEW3D_PT_MeshHelp(Panel):  # 网格面板
    bl_label = "网格"
    bl_idname = "VIEW3D_PT_mesh_help"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "鸣渊黯潮湮灭重构"

    def draw(self, context):
        layout = self.layout
        # 只在选中网格物体时显示按钮
        if context.object and context.object.type == 'MESH':
            row = layout.row()
            row.label(text=f"当前角色模型: {context.object.name}", icon='OUTLINER_OB_MESH')
            row = layout.row()
            row.operator("object.clean_shape_key", text='清除形态键关键帧', icon='OUTLINER_DATA_MESH')
        else:
            layout.label(text="请先选择角色模型", icon='ERROR')


class VIEW3D_PT_BoneKeyframeCleaner(Panel):  # 动画面板
    bl_label = "动画"
    bl_idname = "VIEW3D_PT_BoneKeyframeCleaner"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "鸣渊黯潮湮灭重构"

    def draw(self, context):
        """绘制面板UI界面"""
        layout = self.layout

        # 只在选中骨架时显示按钮
        if context.object and context.object.type == 'ARMATURE':
            # 显示骨架状态信息
            row = layout.row()

            row.label(text=f"当前骨架: {context.object.name}", icon='ARMATURE_DATA')

            # 检查动画状态
            has_animation = False
            has_action = False

            if context.object.animation_data:
                has_animation = True
                if context.object.animation_data.action:
                    has_action = True
                    row = layout.row()
                    row.label(text=f"当前动作: {context.object.animation_data.action.name}", icon='ACTION')

            # 显示警告信息
            if not has_animation:
                layout.label(text="骨架没有动画数据", icon='ERROR')
            elif not has_action:
                layout.label(text="骨架没有分配动作", icon='ERROR')

            # 添加操作按钮
            if has_animation and has_action:
                # 第一行：Bip骨骼按钮
                row = layout.row()
                row.operator("object.delete_bip_keyframes",
                             text="修复物理动画",
                             icon='PHYSICS')

                # 第二行：Bone骨骼按钮
                row = layout.row()
                row.operator("object.delete_bone_keyframes",
                             text="修复角色动画",
                             icon='ARMATURE_DATA')
        else:
            layout.label(text="请先选择骨架对象", icon='ERROR')


class VIEW3D_PT_PanelTwo(Panel):  # 材质面板
    bl_label = "材质"
    bl_idname = "VIEW3D_PT_PanelTwo"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "鸣渊黯潮湮灭重构"

    def draw(self, context):
        layout = self.layout
        # 只在选中网格物体时显示按钮
        if context.object and context.object.type == 'MESH':
            row = layout.row()
            row.label(text=f"当前角色模型: {context.object.name}", icon='OUTLINER_OB_MESH')
            row = layout.row()
            row.operator("object.one_click_texturing", text='一键上材质贴图', icon='NODE_MATERIAL')
            row = layout.row()
            row.operator("object.one_click_render", text='一键渲染', icon='NODE_MATERIAL')
        else:
            layout.label(text="请先选择角色模型", icon='ERROR')


class VIEW3D_PT_BONE(Panel):  # 物理面板
    bl_label = "物理"
    bl_idname = "VIEW3D_PT_BONE"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "鸣渊黯潮湮灭重构"

    def draw(self, context):
        layout = self.layout

        # 只在选中骨架且处于姿态模式时显示详细信息
        if context.object and context.object.type == 'ARMATURE':
            if context.mode == 'POSE':
                # 检查是否有以"bone"为前缀的骨骼
                armature = context.object.data
                has_bone_prefix = any(bone.name.startswith("Bone") for bone in armature.bones)

                if has_bone_prefix:
                    # 显示骨架状态信息
                    row = layout.row()
                    row.label(text=f"当前骨架: {context.object.name}", icon='ARMATURE_DATA')
                    row = layout.row()
                    row.operator("object.add_physics", text="添加物理效果")
                else:
                    layout.label(text="请先选择带物理骨骼的骨架", icon='ERROR')
            else:
                # 不在姿态模式下显示提示信息
                layout.label(text="请前往姿态模式", icon='ERROR')
        else:
            layout.label(text="请先选择骨架", icon='ERROR')


# 新增面板：骨骼关键帧偏移面板
class VIEW3D_PT_BoneKeyframeOffset(Panel):
    bl_label = "骨骼关键帧批量移动"
    bl_idname = "VIEW3D_PT_bone_keyframe_offset"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "鸣渊黯潮湮灭重构"

    def draw(self, context):
        layout = self.layout

        # 只在选中骨架且处于姿态模式时显示面板
        if (context.object and
                context.object.type == 'ARMATURE' and
                context.mode == 'POSE'):

            # 显示骨架状态信息
            row = layout.row()
            row.label(text=f"当前骨架: {context.object.name}", icon='ARMATURE_DATA')

            # 显示选中的骨骼信息
            if context.selected_pose_bones:
                box = layout.box()
                box.label(text="选中的骨骼:")
                for bone in context.selected_pose_bones:
                    row = box.row()
                    row.label(text=bone.name, icon='BONE_DATA')
            else:
                layout.label(text="请选择骨骼", icon='ERROR')
                return

            # 添加偏移值输入框
            scene = context.scene

            # 使用场景属性存储偏移值
            col = layout.column()
            col.prop(scene, "bone_keyframe_offset", text="移动值")

            # 添加应用按钮
            row = layout.row()
            op = row.operator("object.add_offset_to_bone_keyframes",
                              text="确定移动")
            op.offset = scene.bone_keyframe_offset
        else:
            layout.label(text="请先选择骨架并进入姿态模式", icon='ERROR')


class VIEW3D_PT_HelpPanel(Panel):  # 帮助面板
    bl_label = "帮助"
    bl_idname = "VIEW3D_PT_help_panel"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "鸣渊黯潮湮灭重构"

    def draw(self, context):
        layout = self.layout

        # 主标题
        layout.label(text="使用教学", icon='HELP')

        # 超链接按钮
        row = layout.row()
        row.operator("wm.open_url", text='前往视频教程')


# 注册插件类
def register():
    """注册所有的类到blender"""
    bpy.utils.register_class(OBJECT_OT_delete_bip_keyframes)
    bpy.utils.register_class(OBJECT_OT_delete_bone_keyframes)
    bpy.utils.register_class(OBJECT_OT_one_click_texturing)
    bpy.utils.register_class(OBJECT_OT_ADD_PHYSICS)
    bpy.utils.register_class(OBJECT_OT_clean_shape_key)
    bpy.utils.register_class(OBJECT_OT_add_offset_to_bone_keyframes)
    bpy.utils.register_class(OBJECT_OT_optimize_bone_display)
    bpy.utils.register_class(OBJECT_OT_EYES_RIG)
    bpy.utils.register_class(OBJECT_OT_RENDER)
    bpy.utils.register_class(OBJECT_OT_UNBEND)
    bpy.utils.register_class(WM_OT_OpenURL)
    bpy.utils.register_class(VIEW3D_PT_BoneKeyframeCleaner)
    bpy.utils.register_class(VIEW3D_PT_PanelTwo)
    bpy.utils.register_class(VIEW3D_PT_BONE)
    bpy.utils.register_class(VIEW3D_PT_BoneKeyframeOffset)
    bpy.utils.register_class(VIEW3D_PT_BoneDisplayOptimizer)
    bpy.utils.register_class(VIEW3D_PT_MeshHelp)
    bpy.utils.register_class(VIEW3D_PT_HelpPanel)

    # 添加场景属性
    bpy.types.Scene.bone_keyframe_offset = FloatVectorProperty(
        name="骨骼关键帧偏移",
        description="要添加到骨骼关键帧位置的偏移值",
        default=(0.0, 0.0, 0.0),
        subtype='XYZ'
    )


def unregister():
    """从blender中注销所有的类"""
    bpy.utils.unregister_class(OBJECT_OT_delete_bip_keyframes)
    bpy.utils.unregister_class(OBJECT_OT_delete_bone_keyframes)
    bpy.utils.unregister_class(OBJECT_OT_one_click_texturing)
    bpy.utils.unregister_class(OBJECT_OT_ADD_PHYSICS)
    bpy.utils.unregister_class(OBJECT_OT_clean_shape_key)
    bpy.utils.unregister_class(OBJECT_OT_add_offset_to_bone_keyframes)
    bpy.utils.unregister_class(OBJECT_OT_optimize_bone_display)
    bpy.utils.unregister_class(OBJECT_OT_EYES_RIG)
    bpy.utils.unregister_class(OBJECT_OT_UNBEND)
    bpy.utils.unregister_class(OBJECT_OT_RENDER)
    bpy.utils.unregister_class(WM_OT_OpenURL)
    bpy.utils.unregister_class(VIEW3D_PT_BoneKeyframeCleaner)
    bpy.utils.unregister_class(VIEW3D_PT_PanelTwo)
    bpy.utils.unregister_class(VIEW3D_PT_BONE)
    bpy.utils.unregister_class(VIEW3D_PT_BoneKeyframeOffset)
    bpy.utils.unregister_class(VIEW3D_PT_BoneDisplayOptimizer)
    bpy.utils.unregister_class(VIEW3D_PT_MeshHelp)
    bpy.utils.unregister_class(VIEW3D_PT_HelpPanel)

    # 删除场景属性
    del bpy.types.Scene.bone_keyframe_offset


# 直接运行脚本时的入口点
if __name__ == "__main__":
    register()